"""WebAssembly-based test runner for continuous validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from helix.controlpane.wasm_executor import WasmExecutionResult, wasm_executor


@dataclass
class TestRun:
    """Represents a single test execution in WASM sandbox."""

    test_id: str
    code_version: str
    timestamp: datetime
    result: WasmExecutionResult
    status: str  # 'passed', 'failed', 'error'

    @property
    def passed(self) -> bool:
        return self.status == 'passed' and self.result.succeeded


@dataclass
class CodeChange:
    """Tracks a proposed code modification."""

    change_id: str
    application: str
    original_code: str
    modified_code: str
    reason: str
    timestamp: datetime
    approval_status: str  # 'pending', 'approved', 'rejected'
    test_runs: List[TestRun]
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None


class WasmTestRunner:
    """Manages continuous testing of code changes in WebAssembly sandbox."""

    def __init__(
            self,
            wasm_module_path: str | Path,
            test_suite_path: Optional[str | Path] = None,
    ) -> None:
        self.wasm_module_path = Path(wasm_module_path)
        self.test_suite_path = Path(test_suite_path) if test_suite_path else None
        self._test_history: Dict[str, List[TestRun]] = {}

        if not self.wasm_module_path.exists():
            raise FileNotFoundError(
                f"WASM module not found: {self.wasm_module_path}"
            )

    def run_tests(
            self,
            code: str,
            test_id: str,
            code_version: str,
            *,
            env: Optional[Dict[str, str]] = None,
    ) -> TestRun:
        """Execute code in WASM sandbox and return test results."""

        executor = wasm_executor(
            self.wasm_module_path,
            runtime="wasmtime",
            env=env or {},
        )

        try:
            result = executor(code)

            # Determine status based on exit code and output
            if result.succeeded:
                status = 'passed'
            elif result.stderr:
                status = 'error'
            else:
                status = 'failed'

            test_run = TestRun(
                test_id=test_id,
                code_version=code_version,
                timestamp=datetime.now(timezone.utc),
                result=result,
                status=status,
            )

            # Store in history
            self._test_history.setdefault(code_version, []).append(test_run)

            return test_run

        except Exception as exc:
            # Create a failed test run for exceptions
            result = WasmExecutionResult(
                exit_code=1,
                stdout="",
                stderr=str(exc),
            )

            test_run = TestRun(
                test_id=test_id,
                code_version=code_version,
                timestamp=datetime.now(timezone.utc),
                result=result,
                status='error',
            )

            self._test_history.setdefault(code_version, []).append(test_run)
            return test_run

    def get_test_history(self, code_version: str) -> List[TestRun]:
        """Retrieve all test runs for a specific code version."""
        return self._test_history.get(code_version, [])

    def get_latest_test(self, code_version: str) -> Optional[TestRun]:
        """Get the most recent test run for a code version."""
        history = self._test_history.get(code_version, [])
        return history[-1] if history else None


class CodeChangeTracker:
    """Tracks code changes with approval workflow and test history."""

    def __init__(self, test_runner: WasmTestRunner) -> None:
        self.test_runner = test_runner
        self._changes: Dict[str, CodeChange] = {}

    def propose_change(
            self,
            change_id: str,
            application: str,
            original_code: str,
            modified_code: str,
            reason: str,
    ) -> CodeChange:
        """Register a new code change proposal."""

        change = CodeChange(
            change_id=change_id,
            application=application,
            original_code=original_code,
            modified_code=modified_code,
            reason=reason,
            timestamp=datetime.now(timezone.utc),
            approval_status='pending',
            test_runs=[],
        )

        self._changes[change_id] = change

        # Automatically run initial tests
        test_run = self.test_runner.run_tests(
            modified_code,
            test_id=f"{change_id}-initial",
            code_version=change_id,
        )
        change.test_runs.append(test_run)

        return change

    def approve_change(
            self,
            change_id: str,
            approved_by: str,
    ) -> CodeChange:
        """Approve a code change and run final validation tests."""

        change = self._changes.get(change_id)
        if not change:
            raise ValueError(f"Change not found: {change_id}")

        if change.approval_status == 'approved':
            raise ValueError(f"Change already approved: {change_id}")

        # Run final validation before approval
        test_run = self.test_runner.run_tests(
            change.modified_code,
            test_id=f"{change_id}-approval",
            code_version=change_id,
        )
        change.test_runs.append(test_run)

        if not test_run.passed:
            raise ValueError(
                f"Change cannot be approved - tests failed: {test_run.result.stderr}"
            )

        change.approval_status = 'approved'
        change.approved_by = approved_by
        change.approved_at = datetime.now(timezone.utc)

        return change

    def reject_change(self, change_id: str) -> CodeChange:
        """Reject a code change proposal."""

        change = self._changes.get(change_id)
        if not change:
            raise ValueError(f"Change not found: {change_id}")

        change.approval_status = 'rejected'
        return change

    def get_change(self, change_id: str) -> Optional[CodeChange]:
        """Retrieve a specific code change."""
        return self._changes.get(change_id)

    def get_pending_changes(self) -> List[CodeChange]:
        """Get all changes awaiting approval."""
        return [
            change for change in self._changes.values()
            if change.approval_status == 'pending'
        ]

    def get_approved_changes(self) -> List[CodeChange]:
        """Get all approved changes."""
        return [
            change for change in self._changes.values()
            if change.approval_status == 'approved'
        ]

    def retest_change(self, change_id: str) -> TestRun:
        """Run tests again for an existing change."""

        change = self._changes.get(change_id)
        if not change:
            raise ValueError(f"Change not found: {change_id}")

        test_run = self.test_runner.run_tests(
            change.modified_code,
            test_id=f"{change_id}-retest-{len(change.test_runs)}",
            code_version=change_id,
        )
        change.test_runs.append(test_run)

        return test_run


__all__ = [
    "WasmTestRunner",
    "CodeChangeTracker",
    "TestRun",
    "CodeChange",
]