"""Discovery agent identifies upgrade opportunities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List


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
        return task.payload.get("type") == "discover"

    def execute(self, task):  # type: ignore[override]
        matches = [state for state in self.sources if state.name == task.application]
        if not matches:
            return self._result(task.identifier, "not_found", ["repository unknown"])

        repo = matches[0]
        messages = [
            f"python_version={repo.python_version}",
            f"dependency_count={len(repo.dependencies)}",
        ]
        return self._result(task.identifier, "ok", messages)

    def _result(self, task_id: str, status: str, messages: List[str]):
        #from helix.control_plane.orchestrator import TaskResult
        from helix.controlpane.orchestrator import TaskResult

        return TaskResult(task_id, status, messages)