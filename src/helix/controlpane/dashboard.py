"""Dashboard data providers.

This module backs the control pane UI when it lists Python upgrade
suggestions.  The UI simply reads `DashboardService.list()` to obtain the
`UpgradeSummary` objects that have been staged by the backend; the service
does not perform any additional enrichment or side effects beyond returning
the in-memory collection.
"""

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
    """Aggregates upgrade summaries for reporting in the control pane UI."""

    def __init__(self) -> None:
        self._records: Dict[str, UpgradeSummary] = {}

    def upsert(self, summary: UpgradeSummary) -> None:
        self._records[summary.application] = summary

    def list(self) -> List[UpgradeSummary]:
        """Return every stored summary exactly as it was upserted.

        The control pane calls this accessor when rendering upgrade
        suggestions; no evaluation, filtering, or task execution happens as a
        result of reading the data.
        """

        return list(self._records.values())

    def by_status(self, status: str) -> Iterable[UpgradeSummary]:
        return (item for item in self._records.values() if item.status == status)
