"""Discovery agent identifies upgrade opportunities."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Iterable, List


logger = logging.getLogger(__name__)


@dataclass
class RepositoryState:
    name: str
    python_version: str
    dependencies: List[str]


class DiscoveryAgent:
    """Scans repositories and produces upgrade suggestions."""

    name = "discovery"

    def __init__(self, sources: Iterable[RepositoryState]) -> None:
        self.sources = list(sources)

    def can_handle(self, task) -> bool:  # type: ignore[override]
        can_handle = task.payload.get("type") == "discover"
        logger.debug(
            "Discovery agent capability check",
            extra={"task_id": task.identifier, "can_handle": can_handle},
        )
        return can_handle

    def execute(self, task):  # type: ignore[override]
        logger.info("Discovery agent executing", extra={"task_id": task.identifier})
        matches = [state for state in self.sources if state.name == task.application]
        if not matches:
            logger.warning(
                "Repository not found for discovery",
                extra={"task_id": task.identifier, "application": task.application},
            )
            return self._result(task.identifier, "not_found", ["repository unknown"])

        repo = matches[0]
        messages = [
            f"python_version={repo.python_version}",
            f"dependency_count={len(repo.dependencies)}",
        ]
        logger.debug(
            "Discovery results prepared",
            extra={"application": repo.name, "dependencies": len(repo.dependencies)},
        )
        return self._result(task.identifier, "ok", messages)

    def _result(self, task_id: str, status: str, messages: List[str]):
        #from helix.control_plane.orchestrator import TaskResult
        from helix.controlpane.orchestrator import TaskResult

        return TaskResult(task_id, status, messages)