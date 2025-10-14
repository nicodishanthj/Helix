"""Agent coordination and lifecycle management."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Deque, Dict, Iterable, List, MutableMapping, Optional

from .coordination import CoordinationDecision, CoordinationEngine
from .message_bus import Message, MessageBus
from .state import AgentState, AgentStatus


@dataclass
class PendingTask:
    """Metadata about a task waiting to be processed."""

    identifier: str
    payload: Dict[str, object]
    workflow: List[str]
    submitted_at: datetime
    correlation_id: Optional[str] = None


class AgentCoordinator:
    """Coordinates execution of agents and routes messages between them."""

    def __init__(
        self,
        *,
        message_bus: MessageBus | None = None,
        coordination_engine: CoordinationEngine | None = None,
    ) -> None:
        self.bus = message_bus or MessageBus()
        self.engine = coordination_engine or CoordinationEngine()
        self.agents: MutableMapping[str, "BaseHelixAgent"] = {}
        self.agent_states: MutableMapping[str, AgentState] = {}
        self.pending_tasks: Deque[PendingTask] = deque()

    def register_agent(self, agent: "BaseHelixAgent") -> None:
        self.agents[agent.name] = agent
        self.agent_states.setdefault(agent.name, AgentState(agent_id=agent.name))
        self.bus.subscribe(agent.name, agent.handle_message)

    def submit_task(
        self,
        identifier: str,
        payload: Dict[str, object],
        workflow: Iterable[str],
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Submit a new workflow to the coordinator."""

        self.pending_tasks.append(
            PendingTask(
                identifier=identifier,
                payload=dict(payload),
                workflow=list(workflow),
                submitted_at=datetime.utcnow(),
                correlation_id=correlation_id,
            )
        )

    def dispatch_next(self) -> Optional[PendingTask]:
        """Dispatch the next task in the queue according to coordination logic."""

        if not self.pending_tasks:
            return None

        task = self.pending_tasks.popleft()
        decision: CoordinationDecision = self.engine.plan(task.workflow)
        for agent_name in decision.ordered_agents:
            agent = self.agents.get(agent_name)
            if not agent:
                continue
            state = self.agent_states[agent_name]
            state.heartbeat(status=AgentStatus.WORKING, task=task.identifier)
            agent.enqueue_work(task.identifier, task.payload, decision)
        return task

    def broadcast(self, message: Message) -> None:
        self.bus.publish(message)

    def pump_bus(self, limit: Optional[int] = None) -> int:
        return self.bus.pump(limit)

    def heartbeat(self, interval: timedelta = timedelta(seconds=5)) -> None:
        for state in self.agent_states.values():
            state.tick(interval)

    def get_state_snapshot(self) -> Dict[str, AgentState]:
        return {name: state for name, state in self.agent_states.items()}

    def notify_failure(self, agent_name: str, error: Exception) -> None:
        state = self.agent_states.get(agent_name)
        if state:
            state.status = AgentStatus.ERROR
            state.extra["last_error"] = str(error)

    def reassign_task(self, identifier: str, payload: Dict[str, object], workflow: Iterable[str]) -> None:
        self.submit_task(identifier, payload, workflow)


from .agents import BaseHelixAgent  # placed at end to avoid circular import
