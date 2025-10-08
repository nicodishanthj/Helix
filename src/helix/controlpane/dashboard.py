"""Dashboard data providers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List


@dataclass
class UpgradeSummary:
    application: str
    status: str
    pending_tasks: int
    risk_score: float


class DashboardService:
    """Aggregates upgrade summaries for reporting."""

    def __init__(self) -> None:
        self._records: Dict[str, UpgradeSummary] = {}

    def upsert(self, summary: UpgradeSummary) -> None:
        self._records[summary.application] = summary

    def list(self) -> List[UpgradeSummary]:
        return list(self._records.values())

    def by_status(self, status: str) -> Iterable[UpgradeSummary]:
        return (item for item in self._records.values() if item.status == status)
