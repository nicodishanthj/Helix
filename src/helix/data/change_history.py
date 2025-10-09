"""Comprehensive change history tracking with WASM test results."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Iterable, List, Optional


@dataclass
class TestResultSnapshot:
    """Snapshot of a test execution result."""

    test_id: str
    timestamp: datetime
    exit_code: int
    stdout: str
    stderr: str
    passed: bool


@dataclass
class ChangeHistoryEntry:
    """Complete record of a code change with all associated data."""

    change_id: str
    application: str
    component: str

    # Code details
    original_code: str
    modified_code: str
    diff_summary: str

    # Change metadata
    reason: str
    change_type: str  # 'upgrade', 'fix', 'refactor', 'security'
    severity: str  # 'low', 'medium', 'high', 'critical'

    # Lifecycle
    proposed_at: datetime
    proposed_by: str  # system, agent name, or user
    approval_status: str  # 'pending', 'approved', 'rejected', 'rolled_back'
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None

    # Testing
    test_results: List[TestResultSnapshot] = field(default_factory=list)
    total_tests_run: int = 0
    tests_passed: int = 0
    tests_failed: int = 0

    # Deployment
    deployed: bool = False
    deployed_at: Optional[datetime] = None
    rollback_reason: Optional[str] = None
    rolled_back_at: Optional[datetime] = None

    # Tags for filtering
    tags: List[str] = field(default_factory=list)

    @property
    def test_pass_rate(self) -> float:
        """Calculate percentage of tests passed."""
        if self.total_tests_run == 0:
            return 0.0
        return (self.tests_passed / self.total_tests_run) * 100.0

    @property
    def is_safe_to_deploy(self) -> bool:
        """Determine if change is ready for deployment."""
        return (
                self.approval_status == 'approved'
                and self.total_tests_run > 0
                and self.tests_passed == self.total_tests_run
                and not self.deployed
        )


class ChangeHistoryDatabase:
    """Persistent storage for all code changes and their lifecycle."""

    def __init__(self) -> None:
        self._entries: Dict[str, ChangeHistoryEntry] = {}
        self._by_application: Dict[str, List[str]] = {}
        self._by_status: Dict[str, List[str]] = {}

    def add_entry(self, entry: ChangeHistoryEntry) -> None:
        """Store a new change history entry."""

        self._entries[entry.change_id] = entry

        # Index by application
        self._by_application.setdefault(entry.application, []).append(entry.change_id)

        # Index by status
        self._by_status.setdefault(entry.approval_status, []).append(entry.change_id)

    def update_entry(self, change_id: str, **updates) -> ChangeHistoryEntry:
        """Update fields of an existing entry."""

        entry = self._entries.get(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        # Update status index if status changed
        old_status = entry.approval_status

        for key, value in updates.items():
            if hasattr(entry, key):
                setattr(entry, key, value)

        # Reindex if status changed
        if 'approval_status' in updates and updates['approval_status'] != old_status:
            if change_id in self._by_status.get(old_status, []):
                self._by_status[old_status].remove(change_id)
            self._by_status.setdefault(entry.approval_status, []).append(change_id)

        return entry

    def add_test_result(
            self,
            change_id: str,
            test_result: TestResultSnapshot,
    ) -> ChangeHistoryEntry:
        """Add a test result to a change entry."""

        entry = self._entries.get(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        entry.test_results.append(test_result)
        entry.total_tests_run += 1

        if test_result.passed:
            entry.tests_passed += 1
        else:
            entry.tests_failed += 1

        return entry

    def get_entry(self, change_id: str) -> Optional[ChangeHistoryEntry]:
        """Retrieve a specific change entry."""
        return self._entries.get(change_id)

    def list_by_application(self, application: str) -> Iterable[ChangeHistoryEntry]:
        """Get all changes for an application."""
        change_ids = self._by_application.get(application, [])
        return (self._entries[cid] for cid in change_ids if cid in self._entries)

    def list_by_status(self, status: str) -> Iterable[ChangeHistoryEntry]:
        """Get all changes with a specific status."""
        change_ids = self._by_status.get(status, [])
        return (self._entries[cid] for cid in change_ids if cid in self._entries)

    def list_pending_approval(self) -> Iterable[ChangeHistoryEntry]:
        """Get all changes awaiting approval."""
        return self.list_by_status('pending')

    def list_approved(self) -> Iterable[ChangeHistoryEntry]:
        """Get all approved changes."""
        return self.list_by_status('approved')

    def list_deployed(self) -> Iterable[ChangeHistoryEntry]:
        """Get all deployed changes."""
        return (entry for entry in self._entries.values() if entry.deployed)

    def list_safe_to_deploy(self) -> Iterable[ChangeHistoryEntry]:
        """Get all changes ready for deployment."""
        return (entry for entry in self._entries.values() if entry.is_safe_to_deploy)

    def search_by_tags(self, tags: List[str]) -> Iterable[ChangeHistoryEntry]:
        """Find changes matching any of the provided tags."""
        return (
            entry for entry in self._entries.values()
            if any(tag in entry.tags for tag in tags)
        )

    def get_statistics(self, application: Optional[str] = None) -> Dict:
        """Generate statistics about changes."""

        if application:
            entries = list(self.list_by_application(application))
        else:
            entries = list(self._entries.values())

        total = len(entries)
        pending = sum(1 for e in entries if e.approval_status == 'pending')
        approved = sum(1 for e in entries if e.approval_status == 'approved')
        rejected = sum(1 for e in entries if e.approval_status == 'rejected')
        deployed = sum(1 for e in entries if e.deployed)
        rolled_back = sum(1 for e in entries if e.approval_status == 'rolled_back')

        total_tests = sum(e.total_tests_run for e in entries)
        total_passed = sum(e.tests_passed for e in entries)

        return {
            'total_changes': total,
            'pending': pending,
            'approved': approved,
            'rejected': rejected,
            'deployed': deployed,
            'rolled_back': rolled_back,
            'total_tests_run': total_tests,
            'total_tests_passed': total_passed,
            'overall_test_pass_rate': (total_passed / total_tests * 100.0) if total_tests > 0 else 0.0,
        }


__all__ = [
    "ChangeHistoryDatabase",
    "ChangeHistoryEntry",
    "TestResultSnapshot",
]