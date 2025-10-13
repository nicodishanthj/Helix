"""Comprehensive change history tracking with persistence."""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)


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
    original_code: str
    modified_code: str
    diff_summary: str
    reason: str
    change_type: str
    severity: str
    proposed_at: datetime
    proposed_by: str
    approval_status: str
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    test_results: List[TestResultSnapshot] = field(default_factory=list)
    total_tests_run: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    deployed: bool = False
    deployed_at: Optional[datetime] = None
    rollback_reason: Optional[str] = None
    rolled_back_at: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)

    @property
    def test_pass_rate(self) -> float:
        if self.total_tests_run == 0:
            return 0.0
        return (self.tests_passed / self.total_tests_run) * 100.0

    @property
    def is_safe_to_deploy(self) -> bool:
        return (
            self.approval_status == "approved"
            and self.total_tests_run > 0
            and self.tests_passed == self.total_tests_run
            and not self.deployed
        )


class ChangeHistoryDatabase:
    """Persistent storage for all code changes and their lifecycle."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        if db_path is None:
            db_path = Path.home() / ".helix" / "change_history.db"

        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info("Initialising ChangeHistoryDatabase", extra={"db_path": str(self.db_path)})

        self._init_database()

        self._entries: Dict[str, ChangeHistoryEntry] = {}
        self._by_application: Dict[str, List[str]] = {}
        self._by_status: Dict[str, List[str]] = {}

        self._load_entries()

    # ------------------------------------------------------------------
    # Database helpers
    # ------------------------------------------------------------------
    def _get_connection(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_database(self) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS changes (
                change_id TEXT PRIMARY KEY,
                application TEXT NOT NULL,
                component TEXT NOT NULL,
                original_code TEXT,
                modified_code TEXT,
                diff_summary TEXT,
                reason TEXT,
                change_type TEXT,
                severity TEXT,
                proposed_at TEXT,
                proposed_by TEXT,
                approval_status TEXT,
                approved_by TEXT,
                approved_at TEXT,
                total_tests_run INTEGER,
                tests_passed INTEGER,
                tests_failed INTEGER,
                deployed INTEGER,
                deployed_at TEXT,
                rollback_reason TEXT,
                rolled_back_at TEXT,
                tags TEXT
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS test_results (
                change_id TEXT NOT NULL,
                test_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                exit_code INTEGER NOT NULL,
                stdout TEXT,
                stderr TEXT,
                passed INTEGER NOT NULL,
                PRIMARY KEY (change_id, test_id)
            )
            """
        )

        conn.commit()
        conn.close()

    def _load_entries(self) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT change_id, application, component, original_code, modified_code,
                   diff_summary, reason, change_type, severity, proposed_at,
                   proposed_by, approval_status, approved_by, approved_at,
                   total_tests_run, tests_passed, tests_failed, deployed,
                   deployed_at, rollback_reason, rolled_back_at, tags
            FROM changes
            """
        )

        rows = cursor.fetchall()

        entries: Dict[str, ChangeHistoryEntry] = {}
        for row in rows:
            change_id = row[0]
            entry = ChangeHistoryEntry(
                change_id=change_id,
                application=row[1],
                component=row[2],
                original_code=row[3] or "",
                modified_code=row[4] or "",
                diff_summary=row[5] or "",
                reason=row[6] or "",
                change_type=row[7] or "upgrade",
                severity=row[8] or "low",
                proposed_at=datetime.fromisoformat(row[9]) if row[9] else datetime.utcnow(),
                proposed_by=row[10] or "system",
                approval_status=row[11] or "pending",
                approved_by=row[12],
                approved_at=datetime.fromisoformat(row[13]) if row[13] else None,
                total_tests_run=row[14] or 0,
                tests_passed=row[15] or 0,
                tests_failed=row[16] or 0,
                deployed=bool(row[17]),
                deployed_at=datetime.fromisoformat(row[18]) if row[18] else None,
                rollback_reason=row[19],
                rolled_back_at=datetime.fromisoformat(row[20]) if row[20] else None,
                tags=json.loads(row[21]) if row[21] else [],
            )
            entries[change_id] = entry

        cursor.execute(
            """
            SELECT change_id, test_id, timestamp, exit_code, stdout, stderr, passed
            FROM test_results
            ORDER BY datetime(timestamp)
            """
        )

        for change_id, test_id, timestamp, exit_code, stdout, stderr, passed in cursor.fetchall():
            if change_id not in entries:
                continue
            snapshot = TestResultSnapshot(
                test_id=test_id,
                timestamp=datetime.fromisoformat(timestamp),
                exit_code=exit_code,
                stdout=stdout or "",
                stderr=stderr or "",
                passed=bool(passed),
            )
            entries[change_id].test_results.append(snapshot)

        conn.close()

        # Build indexes
        self._entries = entries
        self._by_application = {}
        self._by_status = {}
        for entry in entries.values():
            self._by_application.setdefault(entry.application, []).append(entry.change_id)
            self._by_status.setdefault(entry.approval_status, []).append(entry.change_id)

        logger.debug("Loaded %s change history entries", len(entries))

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------
    def _write_entry(self, entry: ChangeHistoryEntry) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO changes (
                change_id, application, component, original_code, modified_code,
                diff_summary, reason, change_type, severity, proposed_at,
                proposed_by, approval_status, approved_by, approved_at,
                total_tests_run, tests_passed, tests_failed, deployed,
                deployed_at, rollback_reason, rolled_back_at, tags
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.change_id,
                entry.application,
                entry.component,
                entry.original_code,
                entry.modified_code,
                entry.diff_summary,
                entry.reason,
                entry.change_type,
                entry.severity,
                entry.proposed_at.isoformat(),
                entry.proposed_by,
                entry.approval_status,
                entry.approved_by,
                entry.approved_at.isoformat() if entry.approved_at else None,
                entry.total_tests_run,
                entry.tests_passed,
                entry.tests_failed,
                int(entry.deployed),
                entry.deployed_at.isoformat() if entry.deployed_at else None,
                entry.rollback_reason,
                entry.rolled_back_at.isoformat() if entry.rolled_back_at else None,
                json.dumps(entry.tags),
            ),
        )

        conn.commit()
        conn.close()

    def _write_test_result(self, change_id: str, snapshot: TestResultSnapshot) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO test_results (
                change_id, test_id, timestamp, exit_code, stdout, stderr, passed
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                change_id,
                snapshot.test_id,
                snapshot.timestamp.isoformat(),
                snapshot.exit_code,
                snapshot.stdout,
                snapshot.stderr,
                int(snapshot.passed),
            ),
        )

        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def add_entry(self, entry: ChangeHistoryEntry) -> None:
        self._entries[entry.change_id] = entry
        self._by_application.setdefault(entry.application, []).append(entry.change_id)
        self._by_status.setdefault(entry.approval_status, []).append(entry.change_id)

        self._write_entry(entry)

        for snapshot in entry.test_results:
            self._write_test_result(entry.change_id, snapshot)

        logger.info(
            "Change entry added",
            extra={"change_id": entry.change_id, "application": entry.application},
        )

    def update_entry(self, change_id: str, **updates) -> ChangeHistoryEntry:
        entry = self._entries.get(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        old_status = entry.approval_status

        for key, value in updates.items():
            if hasattr(entry, key):
                setattr(entry, key, value)

        if "approval_status" in updates and entry.approval_status != old_status:
            if change_id in self._by_status.get(old_status, []):
                self._by_status[old_status].remove(change_id)
            self._by_status.setdefault(entry.approval_status, []).append(change_id)

        self._write_entry(entry)
        logger.debug("Change entry updated", extra={"change_id": change_id, "fields": list(updates.keys())})

        return entry

    def add_test_result(self, change_id: str, test_result: TestResultSnapshot) -> ChangeHistoryEntry:
        entry = self._entries.get(change_id)
        if not entry:
            raise ValueError(f"Change not found: {change_id}")

        entry.test_results.append(test_result)
        entry.total_tests_run += 1
        if test_result.passed:
            entry.tests_passed += 1
        else:
            entry.tests_failed += 1

        self._write_test_result(change_id, test_result)
        self._write_entry(entry)

        logger.info(
            "Test result stored",
            extra={"change_id": change_id, "test_id": test_result.test_id, "passed": test_result.passed},
        )

        return entry

    def get_entry(self, change_id: str) -> Optional[ChangeHistoryEntry]:
        return self._entries.get(change_id)

    def list_by_application(self, application: str) -> Iterable[ChangeHistoryEntry]:
        change_ids = self._by_application.get(application, [])
        return (self._entries[cid] for cid in change_ids if cid in self._entries)

    def list_by_status(self, status: str) -> Iterable[ChangeHistoryEntry]:
        change_ids = self._by_status.get(status, [])
        return (self._entries[cid] for cid in change_ids if cid in self._entries)

    def list_pending_approval(self) -> Iterable[ChangeHistoryEntry]:
        return self.list_by_status("pending")

    def list_approved(self) -> Iterable[ChangeHistoryEntry]:
        return self.list_by_status("approved")

    def list_deployed(self) -> Iterable[ChangeHistoryEntry]:
        return (entry for entry in self._entries.values() if entry.deployed)

    def list_safe_to_deploy(self) -> Iterable[ChangeHistoryEntry]:
        return (entry for entry in self._entries.values() if entry.is_safe_to_deploy)

    def search_by_tags(self, tags: List[str]) -> Iterable[ChangeHistoryEntry]:
        return (
            entry
            for entry in self._entries.values()
            if any(tag in entry.tags for tag in tags)
        )

    def get_statistics(self, application: Optional[str] = None) -> Dict:
        if application:
            entries = list(self.list_by_application(application))
        else:
            entries = list(self._entries.values())

        total = len(entries)
        pending = sum(1 for e in entries if e.approval_status == "pending")
        approved = sum(1 for e in entries if e.approval_status == "approved")
        rejected = sum(1 for e in entries if e.approval_status == "rejected")
        deployed = sum(1 for e in entries if e.deployed)
        rolled_back = sum(1 for e in entries if e.approval_status == "rolled_back")

        total_tests = sum(e.total_tests_run for e in entries)
        total_passed = sum(e.tests_passed for e in entries)

        return {
            "total_changes": total,
            "pending": pending,
            "approved": approved,
            "rejected": rejected,
            "deployed": deployed,
            "rolled_back": rolled_back,
            "total_tests_run": total_tests,
            "total_tests_passed": total_passed,
            "overall_test_pass_rate": (total_passed / total_tests * 100.0) if total_tests > 0 else 0.0,
        }


__all__ = [
    "ChangeHistoryDatabase",
    "ChangeHistoryEntry",
    "TestResultSnapshot",
]
