"""LangGraph-powered orchestrator for coordinating Helix agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import pairwise
import logging
from typing import Any, Callable, Dict, Iterable, List, Mapping, MutableMapping, Protocol, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph


logger = logging.getLogger(__name__)


class Agent(Protocol):
    """Protocol implemented by task processing agents."""

    name: str

    def can_handle(self, task: "UpgradeTask") -> bool:
        ...

    def execute(self, task: "UpgradeTask") -> "TaskResult":
        ...


@dataclass(frozen=True)
class UpgradeTask:
    """Represents a unit of work for an upgrade workflow."""

    identifier: str
    application: str
    payload: Dict[str, Any]


@dataclass(frozen=True)
class TaskResult:
    """Structured result returned by agents."""

    task_id: str
    status: str
    messages: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class WorkflowEvent:
    """Rich event emitted while the workflow executes."""

    type: str
    timestamp: datetime
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkflowArtifact:
    """Artifacts captured from agent execution for inspection."""

    agent: str
    task_id: str
    created_at: datetime
    payload: Mapping[str, Any]


@dataclass
class InMemoryEventStore:
    """Simple append-only event store."""

    events: List[WorkflowEvent] = field(default_factory=list)

    def append(self, event: WorkflowEvent) -> None:
        self.events.append(event)


@dataclass
class InMemoryArtifactStore:
    """Captures artifacts generated throughout the workflow."""

    artifacts: List[WorkflowArtifact] = field(default_factory=list)

    def append(self, artifact: WorkflowArtifact) -> None:
        self.artifacts.append(artifact)


class WorkflowState(TypedDict):
    """Immutable workflow state tracked by LangGraph."""

    task: UpgradeTask
    status: str
    context: Dict[str, Any]
    results: List[TaskResult]
    events: List[WorkflowEvent]
    error: str | None


class Orchestrator:
    """LangGraph orchestrator coordinating Helix agents."""

    def __init__(
        self,
        agents: Iterable[Agent],
        *,
        context_factory: Callable[[], MutableMapping[str, Any]] | None = None,
    ) -> None:
        self._agents: List[Agent] = list(agents)
        if not self._agents:
            raise ValueError("At least one agent must be registered")

        self.event_store = InMemoryEventStore()
        self.artifact_store = InMemoryArtifactStore()
        self._context_factory = context_factory or (lambda: {})
        self._checkpointer = MemorySaver()
        self._graph_builder: StateGraph[WorkflowState] | None = None
        self._graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(WorkflowState)

        for agent in self._agents:
            graph.add_node(agent.name, self._agent_node(agent))

        agent_names = [agent.name for agent in self._agents]
        graph.set_entry_point(agent_names[0])

        for current, nxt in pairwise(agent_names):
            graph.add_edge(current, nxt)
        graph.add_edge(agent_names[-1], END)

        self._graph_builder = graph
        compiled = graph.compile(checkpointer=self._checkpointer)
        return compiled

    def register(self, agent: Agent) -> None:
        """Register a new agent and rebuild the workflow graph."""

        self._agents.append(agent)
        logger.debug("Agent registered", extra={"agent": getattr(agent, "name", str(agent))})
        self._graph = self._build_graph()

    def visualize_workflow(self) -> str:
        """Return a Mermaid diagram describing the workflow graph."""

        if not self._graph_builder:
            return ""
        graph = self._graph_builder.get_graph()
        return graph.draw_mermaid()  # type: ignore[no-any-return]

    def schedule(self, task: UpgradeTask) -> TaskResult:
        """Execute a task through the LangGraph workflow."""

        logger.info(
            "Scheduling task",
            extra={"task_id": task.identifier, "application": task.application},
        )

        initial_state: WorkflowState = {
            "task": task,
            "status": "pending",
            "context": dict(self._context_factory()),
            "results": [],
            "events": [],
            "error": None,
        }

        state = self._graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": task.identifier}},
        )

        results = state["results"]
        if results:
            result = results[-1]
        else:
            logger.warning("No agent accepted task", extra={"task_id": task.identifier})
            result = TaskResult(task.identifier, "unhandled", ["no agent accepted task"])
            self._record_event(
                "workflow.unhandled",
                {"task_id": task.identifier, "application": task.application},
            )

        if state.get("error"):
            logger.error(
                "Workflow completed with error",
                extra={"task_id": task.identifier, "error": state["error"]},
            )

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _agent_node(self, agent: Agent):
        def node(state: WorkflowState) -> Dict[str, Any]:
            task = state["task"]

            if not agent.can_handle(task):
                event = self._record_event(
                    "agent.skipped",
                    {"agent": agent.name, "task_id": task.identifier},
                )
                return {
                    "events": state["events"] + [event],
                    "status": state["status"],
                }

            start_event = self._record_event(
                "agent.started",
                {"agent": agent.name, "task_id": task.identifier},
            )

            try:
                result = agent.execute(task)
            except Exception as exc:  # pragma: no cover - defensive logging
                error_message = f"{agent.name} failed: {exc}"
                logger.exception(error_message)
                failure_event = self._record_event(
                    "agent.failed",
                    {"agent": agent.name, "task_id": task.identifier, "error": str(exc)},
                )
                failure_result = TaskResult(task.identifier, "error", [error_message])
                return {
                    "status": "error",
                    "error": error_message,
                    "events": state["events"] + [start_event, failure_event],
                    "results": state["results"] + [failure_result],
                }

            completion_event = self._record_event(
                "agent.completed",
                {
                    "agent": agent.name,
                    "task_id": task.identifier,
                    "status": result.status,
                },
            )

            artifact = WorkflowArtifact(
                agent=agent.name,
                task_id=task.identifier,
                created_at=datetime.now(timezone.utc),
                payload={
                    "status": result.status,
                    "messages": list(result.messages),
                },
            )
            self.artifact_store.append(artifact)

            return {
                "status": result.status,
                "results": state["results"] + [result],
                "events": state["events"] + [start_event, completion_event],
                "context": state["context"],
            }

        return node

    def _record_event(self, event_type: str, data: Mapping[str, Any]) -> WorkflowEvent:
        event = WorkflowEvent(
            type=event_type,
            timestamp=datetime.now(timezone.utc),
            data=dict(data),
        )
        self.event_store.append(event)
        return event


__all__ = [
    "Agent",
    "Orchestrator",
    "TaskResult",
    "UpgradeTask",
    "InMemoryArtifactStore",
    "InMemoryEventStore",
    "WorkflowArtifact",
    "WorkflowEvent",
]

