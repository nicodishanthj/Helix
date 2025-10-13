"""Task orchestration for coordinating agents."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Protocol


logger = logging.getLogger(__name__)


class Agent(Protocol):
    """A simplified protocol for agents participating in the orchestrator."""

    name: str

    def can_handle(self, task: "UpgradeTask") -> bool:
        ...

    def execute(self, task: "UpgradeTask") -> "TaskResult":
        ...


@dataclass
class UpgradeTask:
    """Represents a unit of work for an upgrade."""

    identifier: str
    application: str
    payload: Dict[str, str]


@dataclass
class TaskResult:
    """The outcome of a task processed by an agent."""

    task_id: str
    status: str
    messages: List[str] = field(default_factory=list)


class Orchestrator:
    """Simple sequential orchestrator for agent tasks."""

    def __init__(self, agents: Iterable[Agent]) -> None:
        self.agents: List[Agent] = list(agents)

    def schedule(self, task: UpgradeTask) -> TaskResult:
        """Dispatch a task to the first agent that can handle it."""

        logger.info("Scheduling task", extra={"task_id": task.identifier, "application": task.application})
        for agent in self.agents:
            if agent.can_handle(task):
                logger.debug(
                    "Dispatching task to agent",
                    extra={"task_id": task.identifier, "agent": getattr(agent, "name", str(agent))},
                )
                result = agent.execute(task)
                logger.info(
                    "Task completed",
                    extra={"task_id": task.identifier, "status": getattr(result, "status", "unknown")},
                )
                return result
        logger.warning("No agent accepted task", extra={"task_id": task.identifier})
        return TaskResult(task.identifier, "unhandled", ["no agent accepted task"])

    def register(self, agent: Agent) -> None:
        self.agents.append(agent)
        logger.debug("Agent registered", extra={"agent": getattr(agent, "name", str(agent))})