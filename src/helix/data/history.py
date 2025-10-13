"""Persistent upgrade history tracking."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class UpgradeEvent:
    application: str
    component: str
    from_version: str
    to_version: str
    timestamp: datetime
    status: str


class UpgradeHistory:
    """Stores historic upgrade attempts with SQLite persistence."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        if db_path is None:
            db_path = Path.home() / ".helix" / "upgrade_history.db"

        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, List[UpgradeEvent]] = {}

        logger.info("Initialising UpgradeHistory", extra={"db_path": str(self.db_path)})

        self._init_database()
        self._load_cache()

    def _init_database(self) -> None:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS upgrade_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application TEXT NOT NULL,
                component TEXT NOT NULL,
                from_version TEXT NOT NULL,
                to_version TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )

        conn.commit()
        conn.close()

    def _load_cache(self) -> None:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT application, component, from_version, to_version, timestamp, status
            FROM upgrade_events
            ORDER BY datetime(timestamp) DESC
            """
        )
        rows = cursor.fetchall()
        conn.close()

        cache: Dict[str, List[UpgradeEvent]] = {}
        for row in rows:
            event = UpgradeEvent(
                application=row[0],
                component=row[1],
                from_version=row[2],
                to_version=row[3],
                timestamp=datetime.fromisoformat(row[4]),
                status=row[5],
            )
            cache.setdefault(event.application, []).append(event)

        self._cache = cache
        logger.debug("Loaded %s upgrade events into cache", sum(len(v) for v in cache.values()))

    def add(self, event: UpgradeEvent) -> None:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = event.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        cursor.execute(
            """
            INSERT INTO upgrade_events (application, component, from_version, to_version, timestamp, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                event.application,
                event.component,
                event.from_version,
                event.to_version,
                timestamp.isoformat(),
                event.status,
            ),
        )

        conn.commit()
        conn.close()

        self._cache.setdefault(event.application, []).append(event)
        logger.info(
            "Upgrade event recorded",
            extra={"application": event.application, "component": event.component},
        )

    def list(self, application: str) -> Iterable[UpgradeEvent]:
        events = self._cache.get(application)
        if events is None:
            return ()
        return tuple(events)

    def list_recent(self, limit: int = 50) -> List[UpgradeEvent]:
        result: List[UpgradeEvent] = []
        for events in self._cache.values():
            result.extend(events)
        result.sort(key=lambda item: item.timestamp, reverse=True)
        return result[:limit]
