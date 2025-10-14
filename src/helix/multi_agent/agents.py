"""Definitions of specialized agents used in the Helix multi-agent stack."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, TYPE_CHECKING

from .background import BackgroundAgent
from .coordination import CoordinationDecision
from .message_bus import Message
from .rag import RetrievalAugmentedGenerationSystem, RetrievalRequest, RetrievalResult
from .state import AgentState, AgentStatus

if TYPE_CHECKING:  # pragma: no cover - for static analysis only
    from .coordinator import AgentCoordinator
    from .plugins import AgentPlugin


@dataclass
class AgentTask:
    """Represents a unit of work assigned to an agent."""

    identifier: str
    payload: Dict[str, Any]
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentContext:
    """Context object passed to individual agents."""

    task: AgentTask
    documentation: Sequence[RetrievalResult]


@dataclass
class AgentResult:
    """Result produced by an agent."""

    status: str
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)


class BaseHelixAgent(BackgroundAgent):
    """Common functionality for Helix agents."""

    name: str = "base"

    def __init__(
        self,
        *,
        coordinator: "AgentCoordinator" | None = None,
        rag_system: RetrievalAugmentedGenerationSystem | None = None,
    ) -> None:
        super().__init__()
        self.coordinator = coordinator
        self.rag_system = rag_system
        self.state = AgentState(agent_id=self.name)
        self._plugins: List["AgentPlugin"] = []

    def register_plugin(self, plugin: "AgentPlugin") -> None:
        plugin.register_hooks(self)
        self._plugins.append(plugin)

    def enqueue_work(self, identifier: str, payload: Dict[str, Any], decision: CoordinationDecision) -> None:
        metadata = {
            "strategy": decision.strategy.name,
            "ordered_agents": list(decision.ordered_agents),
        }
        self.schedule(AgentTask(identifier=identifier, payload=payload, metadata=metadata))

    def handle_message(self, message: Message) -> None:
        # Default implementation simply stores the last message for debugging.
        self.state.extra["last_message"] = message.message_type

    async def process_task(self, task: AgentTask) -> None:
        self.state.heartbeat(status=AgentStatus.WORKING, task=task.identifier)
        for plugin in self._plugins:
            plugin.on_task_start(task.payload)
        start = time.perf_counter()
        try:
            context = await self._build_context(task)
            result = await self.execute_task(context)
            latency = time.perf_counter() - start
            self.state.metrics.update_latency(latency)
            self.state.mark_task_completed()
            for plugin in self._plugins:
                plugin.on_task_complete(task.payload, result.details)
            self.on_success(task, result)
        except Exception as exc:  # pragma: no cover - defensive
            self.state.metrics.record_failure()
            self.state.mark_task_failed()
            if self.coordinator:
                self.coordinator.notify_failure(self.name, exc)
            self.on_failure(task, exc)

    async def _build_context(self, task: AgentTask) -> AgentContext:
        if self.rag_system:
            request = self.build_retrieval_request(task)
            documentation = await self.rag_system.retrieve(request)
            if documentation:
                self.state.metrics.record_cache_hit()
        else:
            documentation = []
        return AgentContext(task=task, documentation=documentation)

    def build_retrieval_request(self, task: AgentTask) -> RetrievalRequest:
        query = task.payload.get("query") or task.metadata.get("strategy", "python best practices")
        filters = {
            "version": task.payload.get("target_version", "3.11"),
        }
        return RetrievalRequest(query=str(query), top_k=5, filters=filters)

    async def execute_task(self, context: AgentContext) -> AgentResult:  # pragma: no cover - abstract
        raise NotImplementedError

    def on_success(self, task: AgentTask, result: AgentResult) -> None:
        if self.coordinator:
            message = Message(
                message_id=f"msg-{task.identifier}-{self.name}",
                sender=self.name,
                recipients=["suggestion-agent", "consolidation-agent"],
                message_type=f"{self.name}.completed",
                priority="normal",
                payload={"summary": result.summary, "details": result.details},
                timestamp=_now(),
                correlation_id=task.correlation_id,
            )
            self.coordinator.broadcast(message)

    def on_failure(self, task: AgentTask, error: Exception) -> None:
        self.state.extra["last_error"] = str(error)


class DiscoveryAgent(BaseHelixAgent):
    name = "discovery-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        repo = context.task.payload.get("repository", {})
        files = repo.get("files", [])
        dependencies = repo.get("dependencies", {})
        python_files = [path for path in files if path.endswith(".py")]
        dependency_count = len(dependencies)
        upgrade_targets = [name for name, meta in dependencies.items() if meta.get("outdated")]
        summary = f"{len(python_files)} python files, {dependency_count} dependencies"
        details = {
            "python_files": python_files,
            "dependencies": dependencies,
            "upgrade_candidates": upgrade_targets,
        }
        return AgentResult(status="ok", summary=summary, details=details)


class CriticAgent(BaseHelixAgent):
    name = "critic-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        issues = []
        for path, metrics in context.task.payload.get("quality", {}).items():
            complexity = metrics.get("complexity", 0)
            maintainability = metrics.get("maintainability", 1.0)
            if complexity > 10:
                issues.append({"path": path, "issue": "High cyclomatic complexity", "severity": "high"})
            if maintainability < 0.5:
                issues.append({"path": path, "issue": "Low maintainability", "severity": "medium"})
        distribution = {
            "high": sum(1 for issue in issues if issue["severity"] == "high"),
            "medium": sum(1 for issue in issues if issue["severity"] == "medium"),
            "low": sum(1 for issue in issues if issue["severity"] == "low"),
        }
        summary = f"{len(issues)} issues detected"
        details = {"issues": issues, "severity_distribution": distribution}
        return AgentResult(status="ok", summary=summary, details=details)


class ReviewAgent(BaseHelixAgent):
    name = "review-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        vulnerabilities = []
        for dependency, advisory in context.task.payload.get("security", {}).items():
            if advisory.get("severity") in {"high", "critical"}:
                vulnerabilities.append({"dependency": dependency, "advisory": advisory})
        best_practice_violations = context.task.payload.get("best_practices", [])
        summary = f"{len(vulnerabilities)} vulnerabilities, {len(best_practice_violations)} best practice issues"
        details = {
            "vulnerabilities": vulnerabilities,
            "best_practice_violations": best_practice_violations,
        }
        return AgentResult(status="ok", summary=summary, details=details)


class SuggestionAgent(BaseHelixAgent):
    name = "suggestion-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        recommendations = []
        issues = context.task.payload.get("issues", [])
        for issue in issues:
            if issue.get("type") == "complexity":
                recommendations.append({"action": "refactor", "target": issue["path"], "benefit": "readability"})
            elif issue.get("type") == "dependency":
                recommendations.append({"action": "upgrade", "target": issue["package"], "benefit": "security"})
        for doc in context.documentation:
            recommendations.append({
                "action": "consult_docs",
                "target": doc.document_id,
                "reference": doc.metadata.get("url"),
            })
        summary = f"{len(recommendations)} recommendations prepared"
        details = {"recommendations": recommendations}
        return AgentResult(status="ok", summary=summary, details=details)


class ConsolidationAgent(BaseHelixAgent):
    name = "consolidation-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        suggestions: Iterable[Dict[str, Any]] = context.task.payload.get("suggestions", [])
        unique = {}
        for suggestion in suggestions:
            key = (suggestion.get("action"), suggestion.get("target"))
            existing = unique.get(key)
            if existing:
                existing.setdefault("sources", []).append(suggestion)
            else:
                unique[key] = {**suggestion, "sources": [suggestion]}
        prioritized = sorted(unique.values(), key=lambda item: item.get("impact", 1), reverse=True)
        summary = f"{len(prioritized)} consolidated suggestions"
        details = {"prioritized": prioritized}
        return AgentResult(status="ok", summary=summary, details=details)


class CodeRewriteAgent(BaseHelixAgent):
    name = "code-rewrite-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        patches = []
        for suggestion in context.task.payload.get("approved_suggestions", []):
            if suggestion.get("action") == "upgrade":
                patches.append({
                    "type": "dependency_update",
                    "package": suggestion.get("target"),
                    "to_version": suggestion.get("target_version", "latest"),
                })
            elif suggestion.get("action") == "refactor":
                patches.append({
                    "type": "refactor",
                    "path": suggestion.get("target"),
                    "description": "Applied automated refactor",
                })
        summary = f"{len(patches)} changes generated"
        details = {"patches": patches}
        return AgentResult(status="ok", summary=summary, details=details)


class KnowledgeBaseMaintainerAgent(BaseHelixAgent):
    name = "kb-maintainer-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        updates = []
        for source in context.task.payload.get("sources", []):
            updates.append({
                "source": source["name"],
                "indexed_at": _now().isoformat(),
                "documents": len(source.get("documents", [])),
            })
        summary = f"{len(updates)} sources indexed"
        details = {"updates": updates}
        return AgentResult(status="ok", summary=summary, details=details)


class DocumentGeneratorAgent(BaseHelixAgent):
    name = "document-generator-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        documents = []
        for change in context.task.payload.get("changes", []):
            documents.append({
                "title": f"Upgrade report for {change.get('module')}",
                "summary": change.get("summary", ""),
                "generated_at": _now().isoformat(),
            })
        summary = f"{len(documents)} documents produced"
        details = {"documents": documents}
        return AgentResult(status="ok", summary=summary, details=details)


class TestGenerationAgent(BaseHelixAgent):
    name = "test-generation-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        tests = []
        for component in context.task.payload.get("components", []):
            tests.append({
                "component": component,
                "type": "unit",
                "description": f"Auto-generated tests for {component}",
            })
        summary = f"{len(tests)} test cases generated"
        details = {"tests": tests}
        return AgentResult(status="ok", summary=summary, details=details)


class ValidationAgent(BaseHelixAgent):
    name = "validation-agent"

    async def execute_task(self, context: AgentContext) -> AgentResult:
        runs = []
        failures = 0
        for suite in context.task.payload.get("suites", []):
            result = {
                "suite": suite,
                "status": "passed" if suite.get("pass", True) else "failed",
                "duration": suite.get("duration", 0.0),
            }
            if result["status"] == "failed":
                failures += 1
            runs.append(result)
        summary = f"{len(runs)} suites executed ({failures} failures)"
        details = {"runs": runs, "failures": failures}
        return AgentResult(status="ok" if failures == 0 else "warning", summary=summary, details=details)


def _now() -> datetime:
    return datetime.utcnow()
