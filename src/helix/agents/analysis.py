"""Analysis agent performs lightweight risk scoring."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, Iterable, List

logger = logging.getLogger(__name__)


@dataclass
class DependencyInsight:
    name: str
    current_version: str
    latest_version: str

    @property
    def is_outdated(self) -> bool:
        return self.current_version != self.latest_version


class AnalysisAgent:
    """Provides simple risk calculations for candidate upgrades."""

    name = "analysis"

    def __init__(self, insights: Dict[str, Iterable[DependencyInsight]]) -> None:
        self.insights = {key: list(value) for key, value in insights.items()}

    def can_handle(self, task) -> bool:  # type: ignore[override]
        can_handle = task.payload.get("type") == "analyze"
        logger.debug(
            "Analysis agent capability check",
            extra={"task_id": task.identifier, "can_handle": can_handle},
        )
        return can_handle

    def execute(self, task):  # type: ignore[override]
        logger.info("Analysis agent executing", extra={"task_id": task.identifier})
        packages = self.insights.get(task.application, [])
        outdated = [pkg for pkg in packages if pkg.is_outdated]
        risk_score = min(1.0, len(outdated) * 0.1)
        messages = [
            f"outdated_dependencies={len(outdated)}",
            f"risk_score={risk_score:.2f}",
        ]
        logger.debug(
            "Analysis results prepared",
            extra={"application": task.application, "outdated": len(outdated), "risk_score": risk_score},
        )
        return self._result(task.identifier, "ok", messages)

    def _result(self, task_id: str, status: str, messages: List[str]):
        from helix.controlpane.orchestrator import TaskResult

        return TaskResult(task_id, status, messages)