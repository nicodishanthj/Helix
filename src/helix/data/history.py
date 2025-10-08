from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List


@dataclass
class UpgradeEvent:
    application: str
    component: str
    from_version: str
    to_version: str
    timestamp: datetime
    status: str


class UpgradeHistory:
    """Stores historic upgrade attempts."""

    def __init__(self) -> None:
        self._events: Dict[str, List[UpgradeEvent]] = {}

    def add(self, event: UpgradeEvent) -> None:
        self._events.setdefault(event.application, []).append(event)

    def list(self, application: str) -> Iterable[UpgradeEvent]:
        return tuple(self._events.get(application, []))