"""Dashboard data providers."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, Iterable, List


logger = logging.getLogger(__name__)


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
        logger.debug(
            "Dashboard summary upserted",
            extra={"application": summary.application, "status": summary.status},
        )

    def list(self) -> List[UpgradeSummary]:
        logger.info("Listing dashboard summaries", extra={"count": len(self._records)})
        return list(self._records.values())

    def by_status(self, status: str) -> Iterable[UpgradeSummary]:
        logger.debug("Filtering summaries by status", extra={"status": status})
        return (item for item in self._records.values() if item.status == status)
