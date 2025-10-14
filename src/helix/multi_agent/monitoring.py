"""Monitoring and observability primitives for Helix agents."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable

from .state import AgentState


@dataclass
class AgentMetricsSnapshot:
    """Snapshot of metrics used for dashboards."""

    agent_id: str
    timestamp: datetime
    processed_tasks: int
    failed_tasks: int
    avg_latency_s: float
    tokens_consumed: int
    cache_hits: int


class MetricsCollector:
    """Collects and aggregates metrics from agents."""

    def __init__(self) -> None:
        self._history: Dict[str, list[AgentMetricsSnapshot]] = {}

    def record(self, state: AgentState) -> AgentMetricsSnapshot:
        snapshot = AgentMetricsSnapshot(
            agent_id=state.agent_id,
            timestamp=datetime.utcnow(),
            processed_tasks=state.metrics.processed_tasks,
            failed_tasks=state.metrics.failed_tasks,
            avg_latency_s=state.metrics.avg_latency_s,
            tokens_consumed=state.metrics.tokens_consumed,
            cache_hits=state.metrics.cache_hits,
        )
        self._history.setdefault(state.agent_id, []).append(snapshot)
        return snapshot

    def history(self, agent_id: str) -> Iterable[AgentMetricsSnapshot]:
        return tuple(self._history.get(agent_id, ()))

    def latest(self, agent_id: str) -> AgentMetricsSnapshot | None:
        snapshots = self._history.get(agent_id)
        if snapshots:
            return snapshots[-1]
        return None
