"""State management helpers for the Helix control pane UI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Dict, Iterable, List, Optional


class UploadSourceType(str, Enum):
    """Enumerates the supported upload origins for a project."""

    ARCHIVE = "archive"
    FOLDER = "folder"


@dataclass(slots=True)
class UploadSource:
    """Describes where a Python project upload originates from."""

    kind: UploadSourceType
    location: str
    display_name: Optional[str] = None


@dataclass(slots=True)
class UploadSession:
    """Tracks progress for a project upload within the UI."""

    identifier: str
    source: UploadSource
    status: str = "pending"
    bytes_uploaded: int = 0
    bytes_total: Optional[int] = None
    message: Optional[str] = None

    @property
    def progress(self) -> float:
        """Return the fractional completion for the upload."""

        if self.bytes_total in (None, 0):
            # If we do not know the total, treat completion as binary
            return 1.0 if self.status in {"completed", "failed"} else 0.0
        return min(1.0, max(0.0, self.bytes_uploaded / self.bytes_total))


@dataclass(slots=True)
class TaskProgress:
    """Represents the lifecycle of an orchestrated upgrade task."""

    identifier: str
    name: str
    total_steps: int
    completed_steps: int = 0
    status: str = "pending"
    current_message: Optional[str] = None

    @property
    def percent_complete(self) -> float:
        if self.total_steps <= 0:
            return 0.0
        return min(100.0, max(0.0, (self.completed_steps / self.total_steps) * 100.0))


@dataclass(slots=True)
class WasmLogEntry:
    """Captures log messages emitted by the WebAssembly sandbox."""

    timestamp: datetime
    level: str
    message: str
    context: Optional[str] = None


@dataclass(slots=True)
class Suggestion:
    """Represents a proposed code change awaiting approval."""

    identifier: str
    application: str
    modified_code: str
    status: str = "pending"


class ControlPaneUIState:
    """Aggregates upload progress, task lifecycle, and WASM activity for the UI.

    In addition to tracking uploads, orchestrated task progress, and sandbox
    log entries, the state object now coordinates suggestion approvals.  When
    an approval occurs we immediately trigger a WebAssembly execution of the
    proposed code so the UI always reflects the most recent sandbox run.
    """

    def __init__(
        self,
        *,
        max_log_entries: int = 200,
        wasm_executor: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._uploads: Dict[str, UploadSession] = {}
        self._tasks: Dict[str, TaskProgress] = {}
        self._logs: List[WasmLogEntry] = []
        self._max_log_entries = max_log_entries
        self._wasm_executor: Callable[[str], None] = wasm_executor or (lambda _: None)
        self._suggestions: Dict[str, Suggestion] = {}

    # ------------------------------------------------------------------
    # Upload lifecycle
    # ------------------------------------------------------------------
    def start_upload(
        self,
        identifier: str,
        *,
        source: UploadSource,
        bytes_total: Optional[int] = None,
    ) -> UploadSession:
        """Register a new upload session for the UI."""

        session = UploadSession(
            identifier=identifier,
            source=source,
            status="uploading",
            bytes_total=bytes_total,
        )
        self._uploads[identifier] = session
        return session

    def update_upload(
        self,
        identifier: str,
        *,
        bytes_uploaded: Optional[int] = None,
        status: Optional[str] = None,
        message: Optional[str] = None,
    ) -> UploadSession:
        """Modify progress or metadata for an upload session."""

        session = self._uploads[identifier]
        if bytes_uploaded is not None:
            clamped = max(0, bytes_uploaded)
            if session.bytes_total is not None:
                clamped = min(session.bytes_total, clamped)
            session.bytes_uploaded = clamped
        if status is not None:
            session.status = status
        if message is not None:
            session.message = message
        return session

    def complete_upload(self, identifier: str, *, message: Optional[str] = None) -> UploadSession:
        """Mark an upload as completed successfully."""

        session = self.update_upload(identifier, status="completed", message=message)
        if session.bytes_total is not None:
            session.bytes_uploaded = session.bytes_total
        return session

    def fail_upload(self, identifier: str, *, message: Optional[str] = None) -> UploadSession:
        """Mark an upload as failed."""

        return self.update_upload(identifier, status="failed", message=message)

    def get_upload(self, identifier: str) -> UploadSession:
        return self._uploads[identifier]

    def uploads(self) -> Iterable[UploadSession]:
        return self._uploads.values()

    # ------------------------------------------------------------------
    # Task lifecycle
    # ------------------------------------------------------------------
    def register_task(
        self,
        identifier: str,
        *,
        name: str,
        total_steps: int,
    ) -> TaskProgress:
        task = TaskProgress(identifier=identifier, name=name, total_steps=total_steps, status="running")
        self._tasks[identifier] = task
        return task

    def update_task(
        self,
        identifier: str,
        *,
        completed_steps: Optional[int] = None,
        status: Optional[str] = None,
        message: Optional[str] = None,
    ) -> TaskProgress:
        task = self._tasks[identifier]
        if completed_steps is not None:
            task.completed_steps = min(task.total_steps, max(0, completed_steps))
        if status is not None:
            task.status = status
        if message is not None:
            task.current_message = message
        return task

    def complete_task(self, identifier: str, *, message: Optional[str] = None) -> TaskProgress:
        return self.update_task(identifier, status="completed", message=message, completed_steps=self._tasks[identifier].total_steps)

    def fail_task(self, identifier: str, *, message: Optional[str] = None) -> TaskProgress:
        return self.update_task(identifier, status="failed", message=message)

    def get_task(self, identifier: str) -> TaskProgress:
        return self._tasks[identifier]

    def tasks(self) -> Iterable[TaskProgress]:
        return self._tasks.values()

    # ------------------------------------------------------------------
    # WASM logging
    # ------------------------------------------------------------------
    def append_log(
        self,
        level: str,
        message: str,
        *,
        context: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> WasmLogEntry:
        """Add a new sandbox log entry without initiating execution."""

        entry = WasmLogEntry(
            timestamp=timestamp or datetime.now(timezone.utc),
            level=level,
            message=message,
            context=context,
        )
        self._logs.append(entry)
        if len(self._logs) > self._max_log_entries:
            # Keep only the most recent entries.
            self._logs = self._logs[-self._max_log_entries :]
        return entry

    def logs(self) -> Iterable[WasmLogEntry]:
        return list(self._logs)

    # ------------------------------------------------------------------
    # Suggestion lifecycle
    # ------------------------------------------------------------------
    def register_suggestion(
        self,
        identifier: str,
        *,
        application: str,
        modified_code: str,
    ) -> Suggestion:
        """Store a suggestion so the UI can surface it for approval."""

        suggestion = Suggestion(
            identifier=identifier,
            application=application,
            modified_code=modified_code,
        )
        self._suggestions[identifier] = suggestion
        return suggestion

    def approve_suggestion(self, identifier: str) -> Suggestion:
        """Mark a suggestion as approved and trigger WebAssembly execution."""

        suggestion = self._suggestions[identifier]
        suggestion.status = "approved"
        self._wasm_executor(suggestion.modified_code)
        return suggestion

    def get_suggestion(self, identifier: str) -> Suggestion:
        return self._suggestions[identifier]


__all__ = [
    "ControlPaneUIState",
    "TaskProgress",
    "UploadSession",
    "UploadSource",
    "UploadSourceType",
    "WasmLogEntry",
    "Suggestion",
]
