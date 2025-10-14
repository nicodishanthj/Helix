"""Coordination engine responsible for orchestrating agent workflows."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterable, Sequence

from .state import AgentState


class CoordinationStrategy(Enum):
    """High-level strategies available to the coordination engine."""

    SEQUENTIAL = auto()
    PARALLEL = auto()
    COMPETITIVE = auto()
    COLLABORATIVE = auto()


@dataclass
class CoordinationDecision:
    """Represents a decision about how to schedule agents."""

    strategy: CoordinationStrategy
    ordered_agents: Sequence[str]


class CoordinationEngine:
    """Determines the order in which agents should run for a workflow."""

    def __init__(self, default_strategy: CoordinationStrategy = CoordinationStrategy.SEQUENTIAL) -> None:
        self.default_strategy = default_strategy

    def plan(self, workflow: Iterable[str], *, strategy: CoordinationStrategy | None = None) -> CoordinationDecision:
        """Return a decision describing how to coordinate the workflow."""

        chosen_strategy = strategy or self.default_strategy
        agents = list(workflow)
        if chosen_strategy == CoordinationStrategy.SEQUENTIAL:
            ordered = agents
        elif chosen_strategy == CoordinationStrategy.PARALLEL:
            ordered = sorted(agents)
        elif chosen_strategy == CoordinationStrategy.COMPETITIVE:
            ordered = sorted(agents, reverse=True)
        elif chosen_strategy == CoordinationStrategy.COLLABORATIVE:
            ordered = agents
        else:  # pragma: no cover - defensive default
            ordered = agents
        return CoordinationDecision(strategy=chosen_strategy, ordered_agents=ordered)

    def update_state(self, state: AgentState, *, success: bool) -> None:
        """Adjust aggregate metrics based on agent outcome."""

        if success:
            state.mark_task_completed()
        else:
            state.mark_task_failed()
