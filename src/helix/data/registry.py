"""Application registry for Helix."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class ApplicationRecord:
    name: str
    repository_url: str
    owner: str


class ApplicationRegistry:
    """Stores metadata about managed applications."""

    def __init__(self) -> None:
        self._records: Dict[str, ApplicationRecord] = {}

    def register(self, record: ApplicationRecord) -> None:
        self._records[record.name] = record

    def get(self, name: str) -> Optional[ApplicationRecord]:
        return self._records.get(name)

    def list(self) -> Dict[str, ApplicationRecord]:
        return dict(self._records)