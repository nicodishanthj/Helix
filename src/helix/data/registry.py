"""Application registry for Helix with SQLite persistence."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class ApplicationRecord:
    name: str
    repository_url: str
    owner: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ApplicationRegistry:
    """Stores metadata about managed applications with persistence."""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            db_path = Path.home() / ".helix" / "registry.db"

        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info("ApplicationRegistry initializing", extra={"db_path": str(self.db_path)})

        self._init_database()

        logger.info("ApplicationRegistry initialized successfully")

    def _init_database(self) -> None:
        logger.debug("Initializing database schema")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                name TEXT PRIMARY KEY,
                repository_url TEXT NOT NULL,
                owner TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.commit()
        conn.close()

        logger.debug("Database schema initialized")

    def register(self, record: ApplicationRecord) -> None:
        logger.info(
            "Registering application",
            extra={"name": record.name, "owner": record.owner},
        )

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT OR REPLACE INTO applications
                (name, repository_url, owner, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    record.name,
                    record.repository_url,
                    record.owner,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

            conn.commit()

            logger.info("Application registered successfully", extra={"name": record.name})

        except Exception as exc:  # pragma: no cover - defensive
            logger.error(
                "Failed to register application",
                extra={"name": record.name, "error": str(exc)},
                exc_info=True,
            )
            conn.rollback()
            raise
        finally:
            conn.close()

    def get(self, name: str) -> Optional[ApplicationRecord]:
        logger.debug("Retrieving application", extra={"name": name})

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT name, repository_url, owner, created_at, updated_at
            FROM applications
            WHERE name = ?
            """,
            (name,),
        )

        row = cursor.fetchone()
        conn.close()

        if row:
            created_at = datetime.fromisoformat(row[3]) if row[3] else None
            updated_at = datetime.fromisoformat(row[4]) if row[4] else None

            return ApplicationRecord(
                name=row[0],
                repository_url=row[1],
                owner=row[2],
                created_at=created_at,
                updated_at=updated_at,
            )

        logger.debug("Application not found", extra={"name": name})
        return None

    def list(self) -> Dict[str, ApplicationRecord]:
        logger.debug("Listing all applications")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT name, repository_url, owner, created_at, updated_at
            FROM applications
            ORDER BY name
            """
        )

        rows = cursor.fetchall()
        conn.close()

        applications: Dict[str, ApplicationRecord] = {}
        for row in rows:
            created_at = datetime.fromisoformat(row[3]) if row[3] else None
            updated_at = datetime.fromisoformat(row[4]) if row[4] else None

            applications[row[0]] = ApplicationRecord(
                name=row[0],
                repository_url=row[1],
                owner=row[2],
                created_at=created_at,
                updated_at=updated_at,
            )

        logger.debug("Found %s applications", len(applications))
        return applications

    def delete(self, name: str) -> bool:
        logger.info("Deleting application", extra={"name": name})

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("DELETE FROM applications WHERE name = ?", (name,))
        deleted = cursor.rowcount > 0

        conn.commit()
        conn.close()

        if deleted:
            logger.info("Application deleted successfully", extra={"name": name})
        else:
            logger.warning("Application not found for deletion", extra={"name": name})

        return deleted
