"""Continuous testing agent that validates changes in WASM sandbox."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from helix.controlpane.wasm_executor import WasmExecutionResult, wasm_executor
from helix.data.change_history import (
    ChangeHistoryDatabase,
    ChangeHistoryEntry,
    TestResultSnapshot,
)

logger = logging.getLogger(__name__)


@dataclass
class ContinuousTestConfig:
    """Configuration for continuous testing."""

    wasm_module_path: Path
    auto_test_on_change: bool = True
    test_timeout_seconds: int = 300
    max_retries: int = 3
    require_all_tests_pass: bool = True


class ContinuousTestAgent:
    """Agent that continuously tests code changes in WebAssembly sandbox.

    This agent integrates with the change tracking system to automatically
    test modifications, track results, and prevent unsafe changes from
    being deployed.
    """

    name = "continuous_test"

    def __init__(
            self,
            config: ContinuousTestConfig,
            history_db: ChangeHistoryDatabase,
    ) -> None:
        self.config = config
        self.history_db = history_db
        self._active_tests: Dict[str, bool] = {}

    def can_handle(self, task) -> bool:
        """Determine if this agent can handle the task."""
        can_handle = task.payload.get("type") in ["test", "validate", "continuous_test"]
        logger.debug(
            "Checking task capability",
            extra={"task_id": task.identifier, "can_handle": can_handle},
        )
        return task.payload.get("type") in ["test", "validate", "continuous_test"]

    def execute(self, task) -> Dict:
        """Execute continuous testing for a change."""

        change_id = task.payload.get("change_id")
        if not change_id:
            logger.error("Continuous test task missing change_id", extra={"task_id": task.identifier})
            return self._result(task.identifier, "error", ["missing change_id"])

        entry = self.history_db.get_entry(change_id)
        if not entry:
            logger.error(
                "Change not found for continuous test",
                extra={"task_id": task.identifier, "change_id": change_id},
            )
            return self._result(task.identifier, "error", [f"change not found: {change_id}"])

        # Run tests
        logger.info(
            "Running WASM tests",
            extra={"task_id": task.identifier, "change_id": change_id},
        )
        test_result = self._run_wasm_test(entry)

        # Store result in history
        snapshot = TestResultSnapshot(
            test_id=f"{change_id}-{len(entry.test_results)}",
            timestamp=datetime.now(timezone.utc),
            exit_code=test_result.exit_code,
            stdout=test_result.stdout,
            stderr=test_result.stderr,
            passed=test_result.succeeded,
        )

        self.history_db.add_test_result(change_id, snapshot)

        # Determine status
        if test_result.succeeded:
            status = "passed"
            messages = [
                f"tests_passed=1",
                f"change_id={change_id}",
                f"exit_code={test_result.exit_code}",
            ]
            logger.info(
                "Continuous test succeeded",
                extra={"change_id": change_id, "exit_code": test_result.exit_code},
            )
        else:
            status = "failed"
            messages = [
                f"tests_failed=1",
                f"change_id={change_id}",
                f"exit_code={test_result.exit_code}",
                f"error={test_result.stderr[:200]}",
            ]
            logger.warning(
                "Continuous test failed",
                extra={"change_id": change_id, "exit_code": test_result.exit_code},
            )

        return self._result(task.identifier, status, messages)

    def _run_wasm_test(self, entry: ChangeHistoryEntry) -> WasmExecutionResult:
        """Execute the modified code in WASM sandbox."""

        executor = wasm_executor(
            self.config.wasm_module_path,
            runtime="wasmtime",
            env={
                "CHANGE_ID": entry.change_id,
                "APPLICATION": entry.application,
                "TEST_MODE": "true",
            },
        )

        try:
            result = executor(entry.modified_code)
            return result
        except Exception as exc:
            # Return a failed result for exceptions
            logger.exception(
                "Exception during WASM execution",
                extra={"change_id": entry.change_id, "application": entry.application},
            )
            return WasmExecutionResult(
                exit_code=1,
                stdout="",
                stderr=f"Exception during WASM execution: {str(exc)}",
            )

    def test_change(self, change_id: str) -> TestResultSnapshot:
        """Manually trigger a test for a specific change."""

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        logger.info("Manual test triggered", extra={"change_id": change_id})
        # Mark as active
        self._active_tests[change_id] = True

        try:
            result = self._run_wasm_test(entry)

            snapshot = TestResultSnapshot(
                test_id=f"{change_id}-manual-{len(entry.test_results)}",
                timestamp=datetime.now(timezone.utc),
                exit_code=result.exit_code,
                stdout=result.stdout,
                stderr=result.stderr,
                passed=result.succeeded,
            )

            self.history_db.add_test_result(change_id, snapshot)
            return snapshot

        finally:
            self._active_tests.pop(change_id, None)

    def validate_for_approval(self, change_id: str) -> bool:
        """Run validation tests before allowing approval.

        Returns True if the change passes all tests and is safe to approve.
        """

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        # Run fresh test
        snapshot = self.test_change(change_id)

        if not snapshot.passed:
            return False

        # Check if we require all historical tests to pass
        if self.config.require_all_tests_pass:
            return all(test.passed for test in entry.test_results)

        # Otherwise just check the latest test
        return snapshot.passed

    def retest_all_pending(self) -> Dict[str, bool]:
        """Run tests for all pending changes.

        Returns a dict mapping change_id to test result (True=passed).
        """

        results = {}

        for entry in self.history_db.list_pending_approval():
            try:
                snapshot = self.test_change(entry.change_id)
                results[entry.change_id] = snapshot.passed
                logger.debug(
                    "Retest completed",
                    extra={"change_id": entry.change_id, "passed": snapshot.passed},
                )
            except Exception as exc:
                results[entry.change_id] = False
                logger.exception(
                    "Retest failed",
                    extra={"change_id": entry.change_id, "error": str(exc)},
                )

        return results

    def get_test_summary(self, change_id: str) -> Dict:
        """Get a summary of all tests for a change."""

        entry = self.history_db.get_entry(change_id)
        if not entry:
            return {}

        return {
            'change_id': change_id,
            'total_tests': entry.total_tests_run,
            'passed': entry.tests_passed,
            'failed': entry.tests_failed,
            'pass_rate': entry.test_pass_rate,
            'latest_test': {
                'timestamp': entry.test_results[-1].timestamp.isoformat() if entry.test_results else None,
                'passed': entry.test_results[-1].passed if entry.test_results else None,
            },
            'is_safe': entry.is_safe_to_deploy,
        }

    def _result(self, task_id: str, status: str, messages: List[str]) -> Dict:
        """Create a standardized result dictionary."""
        return {
            'task_id': task_id,
            'status': status,
            'messages': messages,
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }


__all__ = ["ContinuousTestAgent", "ContinuousTestConfig"]