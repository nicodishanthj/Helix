"""Enhanced UI state with full WASM testing and approval workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional

from helix.agents.continuous_test_agent import ContinuousTestAgent
from helix.controlpane.ui_state import (
    ControlPaneUIState,
    Suggestion,
    TaskProgress,
    UploadSession,
    WasmLogEntry,
)
from helix.data.change_history import (
    ChangeHistoryDatabase,
    ChangeHistoryEntry,
    TestResultSnapshot,
)


class EnhancedControlPaneUIState(ControlPaneUIState):
    """Extended UI state with integrated change tracking and testing.

    This enhanced version adds:
    - Full change history tracking
    - Automatic WASM testing on change proposals
    - Approval workflow with validation
    - Deployment tracking
    - Rollback capability
    """

    def __init__(
            self,
            *,
            max_log_entries: int = 200,
            wasm_executor: Optional[Callable[[str], None]] = None,
            test_agent: Optional[ContinuousTestAgent] = None,
            history_db: Optional[ChangeHistoryDatabase] = None,
    ) -> None:
        super().__init__(
            max_log_entries=max_log_entries,
            wasm_executor=wasm_executor,
        )
        self.test_agent = test_agent
        self.history_db = history_db or ChangeHistoryDatabase()
        self._change_id_to_suggestion: Dict[str, str] = {}

    def propose_code_change(
            self,
            change_id: str,
            application: str,
            component: str,
            original_code: str,
            modified_code: str,
            reason: str,
            change_type: str = 'upgrade',
            severity: str = 'medium',
            proposed_by: str = 'system',
            tags: Optional[List[str]] = None,
    ) -> ChangeHistoryEntry:
        """Propose a new code change with automatic testing.

        This creates both a history entry and a UI suggestion, and
        automatically runs initial tests if a test agent is configured.
        """

        # Create history entry
        entry = ChangeHistoryEntry(
            change_id=change_id,
            application=application,
            component=component,
            original_code=original_code,
            modified_code=modified_code,
            diff_summary=self._generate_diff_summary(original_code, modified_code),
            reason=reason,
            change_type=change_type,
            severity=severity,
            proposed_at=datetime.now(timezone.utc),
            proposed_by=proposed_by,
            approval_status='pending',
            tags=tags or [],
        )

        self.history_db.add_entry(entry)

        # Create UI suggestion
        suggestion = self.register_suggestion(
            identifier=f"suggestion-{change_id}",
            application=application,
            modified_code=modified_code,
        )

        self._change_id_to_suggestion[change_id] = suggestion.identifier

        # Log the proposal
        self.append_log(
            'info',
            f"Code change proposed: {change_id}",
            context=f"application={application}, component={component}, severity={severity}",
        )

        # Run initial tests if agent available
        if self.test_agent:
            try:
                test_result = self.test_agent.test_change(change_id)

                if test_result.passed:
                    self.append_log(
                        'info',
                        f"Initial tests passed for {change_id}",
                        context=f"exit_code={test_result.exit_code}",
                    )
                else:
                    self.append_log(
                        'warning',
                        f"Initial tests failed for {change_id}",
                        context=f"exit_code={test_result.exit_code}, error={test_result.stderr[:100]}",
                    )
            except Exception as exc:
                self.append_log(
                    'error',
                    f"Test execution failed for {change_id}",
                    context=str(exc),
                )

        return entry

    def approve_code_change(
            self,
            change_id: str,
            approved_by: str,
            *,
            skip_validation: bool = False,
    ) -> ChangeHistoryEntry:
        """Approve a code change after validation.

        By default, this runs validation tests before approval.
        Set skip_validation=True to bypass (not recommended).
        """

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        if entry.approval_status == 'approved':
            raise ValueError(f"Change already approved: {change_id}")

        # Run validation tests unless skipped
        if not skip_validation and self.test_agent:
            is_valid = self.test_agent.validate_for_approval(change_id)

            if not is_valid:
                self.append_log(
                    'error',
                    f"Cannot approve {change_id} - validation failed",
                    context=f"approved_by={approved_by}",
                )
                raise ValueError(f"Change {change_id} failed validation tests")

            self.append_log(
                'info',
                f"Validation passed for {change_id}",
                context=f"approved_by={approved_by}",
            )

        # Update history entry
        self.history_db.update_entry(
            change_id,
            approval_status='approved',
            approved_by=approved_by,
            approved_at=datetime.now(timezone.utc),
        )

        # Update UI suggestion if exists
        suggestion_id = self._change_id_to_suggestion.get(change_id)
        if suggestion_id:
            try:
                self.approve_suggestion(suggestion_id)
            except Exception:
                pass  # Suggestion might not exist

        # Log approval
        self.append_log(
            'info',
            f"Code change approved: {change_id}",
            context=f"approved_by={approved_by}",
        )

        return self.history_db.get_entry(change_id)

    def reject_code_change(
            self,
            change_id: str,
            reason: Optional[str] = None,
    ) -> ChangeHistoryEntry:
        """Reject a code change proposal."""

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        self.history_db.update_entry(
            change_id,
            approval_status='rejected',
        )

        self.append_log(
            'info',
            f"Code change rejected: {change_id}",
            context=reason or "no reason provided",
        )

        return self.history_db.get_entry(change_id)

    def deploy_change(
            self,
            change_id: str,
    ) -> ChangeHistoryEntry:
        """Mark a change as deployed."""

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        if entry.approval_status != 'approved':
            raise ValueError(f"Cannot deploy unapproved change: {change_id}")

        if not entry.is_safe_to_deploy:
            raise ValueError(f"Change {change_id} is not safe to deploy")

        self.history_db.update_entry(
            change_id,
            deployed=True,
            deployed_at=datetime.now(timezone.utc),
        )

        self.append_log(
            'info',
            f"Code change deployed: {change_id}",
            context=f"application={entry.application}",
        )

        return self.history_db.get_entry(change_id)

    def rollback_change(
            self,
            change_id: str,
            reason: str,
    ) -> ChangeHistoryEntry:
        """Rollback a deployed change."""

        entry = self.history_db.get_entry(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        if not entry.deployed:
            raise ValueError(f"Change {change_id} is not deployed")

        self.history_db.update_entry(
            change_id,
            approval_status='rolled_back',
            rollback_reason=reason,
            rolled_back_at=datetime.now(timezone.utc),
        )

        self.append_log(
            'warning',
            f"Code change rolled back: {change_id}",
            context=f"reason={reason}",
        )

        return self.history_db.get_entry(change_id)

    def get_pending_approvals(self) -> Iterable[ChangeHistoryEntry]:
        """Get all changes awaiting approval."""
        return self.history_db.list_pending_approval()

    def get_approved_changes(self) -> Iterable[ChangeHistoryEntry]:
        """Get all approved changes."""
        return self.history_db.list_approved()

    def get_safe_to_deploy(self) -> Iterable[ChangeHistoryEntry]:
        """Get all changes ready for deployment."""
        return self.history_db.list_safe_to_deploy()

    def get_change_history(self, application: str) -> Iterable[ChangeHistoryEntry]:
        """Get all changes for a specific application."""
        return self.history_db.list_by_application(application)

    def get_statistics(self, application: Optional[str] = None) -> Dict:
        """Get statistics about changes and tests."""
        return self.history_db.get_statistics(application)

    def retest_change(self, change_id: str) -> TestResultSnapshot:
        """Manually trigger a retest for a change."""

        if not self.test_agent:
            raise ValueError("Test agent not configured")

        self.append_log(
            'info',
            f"Retesting change: {change_id}",
        )

        result = self.test_agent.test_change(change_id)

        self.append_log(
            'info' if result.passed else 'warning',
            f"Retest {'passed' if result.passed else 'failed'}: {change_id}",
            context=f"exit_code={result.exit_code}",
        )

        return result

    def _generate_diff_summary(self, original: str, modified: str) -> str:
        """Generate a simple diff summary."""

        original_lines = original.count('\n') + 1
        modified_lines = modified.count('\n') + 1

        return f"{modified_lines - original_lines:+d} lines"


__all__ = ["EnhancedControlPaneUIState"]