"""Execution agent applies upgrades and runs tests."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

logger = logging.getLogger(__name__)


@dataclass
class TestResult:
    name: str
    passed: bool
    details: str = ""


class ExecutionAgent:
    """Simulates applying changes and validating results."""

    name = "execution"

    def __init__(self, test_suite: List[TestResult]) -> None:
        self.test_suite = test_suite

    def can_handle(self, task) -> bool:  # type: ignore[override]
        can_handle = task.payload.get("type") == "execute"
        logger.debug(
            "Execution agent capability check",
            extra={"task_id": task.identifier, "can_handle": can_handle},
        )
        return can_handle

    def execute(self, task):  # type: ignore[override]
        logger.info("Execution agent running", extra={"task_id": task.identifier})
        failures = [test for test in self.test_suite if not test.passed]
        status = "ok" if not failures else "failed"
        messages = [f"tests_total={len(self.test_suite)}", f"tests_failed={len(failures)}"]
        if failures:
            failed_names = ", ".join(test.name for test in failures)
            messages.append(f"failed_tests={failed_names}")
            logger.warning(
                "Execution agent detected failures",
                extra={"task_id": task.identifier, "failed_tests": failed_names},
            )
        else:
            logger.debug(
                "Execution agent all tests passed",
                extra={"task_id": task.identifier, "tests": len(self.test_suite)},
            )
        return self._result(task.identifier, status, messages)

    def _result(self, task_id: str, status: str, messages: List[str]):
        from helix.controlpane.orchestrator import TaskResult

        return TaskResult(task_id, status, messages)