"""Runtime state tracking for Helix agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Dict, Optional


class AgentStatus(Enum):
    """High-level lifecycle states for an agent."""

    IDLE = auto()
    WORKING = auto()
    WAITING = auto()
    ERROR = auto()


@dataclass
class AgentMetrics:
    """Lightweight metrics emitted by agents."""

    processed_tasks: int = 0
    failed_tasks: int = 0
    avg_latency_s: float = 0.0
    tokens_consumed: int = 0
    cache_hits: int = 0

    def update_latency(self, new_latency: float) -> None:
        self.processed_tasks += 1
        alpha = 0.2
        if self.avg_latency_s == 0:
            self.avg_latency_s = new_latency
        else:
            self.avg_latency_s = (1 - alpha) * self.avg_latency_s + alpha * new_latency

    def record_failure(self) -> None:
        self.failed_tasks += 1

    def record_tokens(self, tokens: int) -> None:
        self.tokens_consumed += tokens

    def record_cache_hit(self) -> None:
        self.cache_hits += 1


@dataclass
class AgentState:
    """Tracks the runtime state for a single agent."""

    agent_id: str
    status: AgentStatus = AgentStatus.IDLE
    current_task: Optional[str] = None
    completed_tasks: int = 0
    failed_tasks: int = 0
    uptime: timedelta = field(default_factory=timedelta)
    last_heartbeat: datetime = field(default_factory=datetime.utcnow)
    metrics: AgentMetrics = field(default_factory=AgentMetrics)
    extra: Dict[str, str] = field(default_factory=dict)

    def heartbeat(self, *, status: AgentStatus | None = None, task: Optional[str] = None) -> None:
        """Update the agent heartbeat while optionally adjusting status."""

        self.last_heartbeat = datetime.utcnow()
        if status is not None:
            self.status = status
        if task is not None:
            self.current_task = task

    def mark_task_completed(self) -> None:
        self.completed_tasks += 1
        self.current_task = None
        self.status = AgentStatus.IDLE

    def mark_task_failed(self) -> None:
        self.failed_tasks += 1
        self.current_task = None
        self.status = AgentStatus.ERROR

    def tick(self, interval: timedelta) -> None:
        """Increment uptime with a background scheduler tick."""

        self.uptime += interval
