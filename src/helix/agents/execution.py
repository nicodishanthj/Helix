"""Execution agent applies upgrades and runs tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class TestResult:
    name: str
    passed: bool
    details: str = ""


class ExecutionAgent:
    """Simulates applying changes and validating results.

    The agent only activates when the orchestrator dispatches a task whose
    payload declares ``type="execute"``.  It reports test outcomes but never
    reacts directly to UI approval events or dashboard interactions.
    """

    name = "execution"

    def __init__(self, test_suite: List[TestResult]) -> None:
        self.test_suite = test_suite

    def can_handle(self, task) -> bool:  # type: ignore[override]
        return task.payload.get("type") == "execute"

    def execute(self, task):  # type: ignore[override]
        failures = [test for test in self.test_suite if not test.passed]
        status = "ok" if not failures else "failed"
        messages = [f"tests_total={len(self.test_suite)}", f"tests_failed={len(failures)}"]
        if failures:
            failed_names = ", ".join(test.name for test in failures)
            messages.append(f"failed_tests={failed_names}")
        return self._result(task.identifier, status, messages)

    def _result(self, task_id: str, status: str, messages: List[str]):
        from helix.controlpane.orchestrator import TaskResult

        return TaskResult(task_id, status, messages)
