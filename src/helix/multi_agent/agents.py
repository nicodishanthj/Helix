"""Definitions of specialized agents used in the Helix multi-agent stack.

This module defines the role-specific agents that participate in Helix's
multi-agent workflows.  Historically each agent implemented its own bespoke
logic without a consistent contract for the structure of its results.  That
made it harder for downstream consumers to reason about the quality of the
agents' outputs and opened the door for hallucinated fields to silently slip
through.  To improve efficiency, accuracy, and resilience against hallucinated
responses we now layer a light-weight validation framework on top of the
existing agents.

Each agent describes the schema of the ``details`` dictionary it emits via a
set of :class:`FieldRule` definitions.  The :class:`AgentOutputValidator`
enforces those rules, normalises the emitted payload, and captures any ignored
fields for debugging.  The goal is to keep the runtime overhead minimal while
still providing deterministic, well-structured data for every workflow stage.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
    TYPE_CHECKING,
)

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


@dataclass(frozen=True)
class FieldRule:
    """Describe a field that must be present in an agent result.

    Parameters
    ----------
    key:
        The dictionary key that should exist in the ``details`` payload.
    type:
        The expected Python type (or tuple of types) for the value.
    required:
        Whether the key must be present.  Optional fields are silently
        skipped when missing.
    normaliser:
        Optional callable that receives the raw value and must return the
        validated/normalised value.  This makes it possible to express
        domain-specific checks (for example "list of strings").
    """

    key: str
    type: type | Tuple[type, ...]
    required: bool = True
    normaliser: Callable[[Any], Any] | None = None


class AgentValidationError(Exception):
    """Raised when an agent produces details that fail schema validation."""


class AgentOutputValidator:
    """Validate and normalise the ``details`` emitted by an agent.

    The validator enforces required keys, type contracts, and applies optional
    normalisation hooks.  Any unexpected fields are dropped to keep downstream
    consumers safe from hallucinated content while also being recorded on the
    agent's state for observability.
    """

    def __init__(self, *, fields: Sequence[FieldRule], allow_extra: bool = False) -> None:
        if not fields:
            raise ValueError("AgentOutputValidator requires at least one field")
        self._fields: Dict[str, FieldRule] = {field.key: field for field in fields}
        self._allow_extra = allow_extra

    @property
    def required_keys(self) -> Set[str]:
        return {key for key, field in self._fields.items() if field.required}

    def validate(self, details: Dict[str, Any] | None) -> Tuple[Dict[str, Any], Set[str]]:
        """Validate the payload and return a normalised copy plus ignored keys."""

        if details is None:
            details = {}
        if not isinstance(details, dict):  # pragma: no cover - defensive guard
            raise AgentValidationError("Agent details must be a mapping")

        validated: Dict[str, Any] = {}
        for key, field in self._fields.items():
            if key not in details:
                if field.required:
                    raise AgentValidationError(f"Missing required detail '{key}'")
                continue
            value = details[key]
            if not isinstance(value, field.type):
                raise AgentValidationError(
                    f"Detail '{key}' expected type {field.type!r} but received {type(value)!r}"
                )
            if field.normaliser:
                value = field.normaliser(value)
            validated[key] = value

        extras = set(details) - set(self._fields)
        if extras and not self._allow_extra:
            # Extras are dropped by design; callers may opt-in via ``allow_extra``.
            return validated, extras

        for key in extras:
            validated[key] = details[key]
        return validated, set()


def _ensure_list_of_strings(value: Iterable[Any]) -> List[str]:
    if not isinstance(value, Iterable):  # pragma: no cover - defensive
        raise AgentValidationError("Expected an iterable of strings")
    normalised: List[str] = []
    seen: Set[str] = set()
    for item in value:
        text = str(item)
        if text not in seen:
            seen.add(text)
            normalised.append(text)
    return normalised


def _ensure_list_of_dicts(
    value: Iterable[Any],
    required_keys: Set[str],
    *,
    allow_additional: bool = False,
) -> List[Dict[str, Any]]:
    if not isinstance(value, Iterable):  # pragma: no cover - defensive
        raise AgentValidationError("Expected an iterable of mappings")
    normalised: List[Dict[str, Any]] = []
    for entry in value:
        if not isinstance(entry, dict):
            raise AgentValidationError("Expected each item to be a mapping")
        missing = required_keys - set(entry)
        if missing:
            raise AgentValidationError(f"Entry missing required keys: {sorted(missing)}")
        if allow_additional:
            cleaned = dict(entry)
        else:
            cleaned = {key: entry[key] for key in required_keys}
        normalised.append(cleaned)
    return normalised


class BaseHelixAgent(BackgroundAgent):
    """Common functionality for Helix agents."""

    name: str = "base"
    output_validator: AgentOutputValidator | None = None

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
            result = self._normalize_result(result)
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

    def _normalize_result(self, result: AgentResult) -> AgentResult:
        if self.output_validator is None:
            if result.details is None:
                result.details = {}
            return result

        validated, extras = self.output_validator.validate(result.details)
        if extras:
            ignored = self.state.extra.setdefault("ignored_detail_keys", [])
            for key in sorted(extras):
                if key not in ignored:
                    ignored.append(key)
        result.details = validated
        return result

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("python_files", list, normaliser=lambda value: _ensure_list_of_strings(value)),
            FieldRule("dependencies", dict),
            FieldRule("upgrade_candidates", list, normaliser=lambda value: _ensure_list_of_strings(value)),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule(
                "issues",
                list,
                normaliser=lambda value: _ensure_list_of_dicts(
                    value, {"path", "issue", "severity"}, allow_additional=True
                ),
            ),
            FieldRule("severity_distribution", dict),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule(
                "vulnerabilities",
                list,
                normaliser=lambda value: _ensure_list_of_dicts(
                    value, {"dependency", "advisory"}, allow_additional=True
                ),
            ),
            FieldRule("best_practice_violations", list, normaliser=_ensure_list_of_strings),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("recommendations", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"action", "target"}, allow_additional=True)),
        ]
    )

    async def execute_task(self, context: AgentContext) -> AgentResult:
        recommendations = []
        issues = context.task.payload.get("issues", [])
        for issue in issues:
            if issue.get("type") == "complexity":
                recommendations.append({"action": "refactor", "target": issue["path"], "benefit": "readability"})
            elif issue.get("type") == "dependency":
                recommendations.append({"action": "upgrade", "target": issue["package"], "benefit": "security"})
        documented_docs = {}
        for doc in context.documentation:
            target = str(doc.document_id)
            documented_docs.setdefault(target, doc)
        for target, doc in documented_docs.items():
            recommendations.append(
                {
                    "action": "consult_docs",
                    "target": target,
                    "reference": doc.metadata.get("url"),
                }
            )
        summary = f"{len(recommendations)} recommendations prepared"
        details = {"recommendations": recommendations}
        return AgentResult(status="ok", summary=summary, details=details)


class ConsolidationAgent(BaseHelixAgent):
    name = "consolidation-agent"
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("prioritized", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"action", "target", "sources"}, allow_additional=True)),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("patches", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"type"}, allow_additional=True)),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("updates", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"source", "indexed_at", "documents"})),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("documents", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"title", "summary", "generated_at"})),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("tests", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"component", "type", "description"})),
        ]
    )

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
    output_validator = AgentOutputValidator(
        fields=[
            FieldRule("runs", list, normaliser=lambda value: _ensure_list_of_dicts(value, {"suite", "status", "duration"}, allow_additional=True)),
            FieldRule("failures", int),
        ]
    )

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
