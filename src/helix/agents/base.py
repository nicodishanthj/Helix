"""Base agent abstractions for the Helix workflow."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from ..events import Artifact, Event
from ..logging import get_logger
from ..stores import InMemoryArtifactStore, InMemoryEventStore


class Agent(ABC):
    """Common functionality shared across Helix agents."""

    def __init__(
        self,
        name: str,
        event_store: InMemoryEventStore,
        artifact_store: InMemoryArtifactStore,
    ) -> None:
        self.name = name
        self.event_store = event_store
        self.artifact_store = artifact_store
        self.logger = get_logger(name)

    def emit_event(self, event_type: str, message: str, **data: Any) -> Event:
        event = Event(type=event_type, message=message, data=data, source=self.name)
        self.event_store.append(event)
        self.logger.info("%s: %s", event_type, message)
        return event

    def persist_artifact(
        self, name: str, payload: Any, metadata: Optional[Dict[str, Any]] = None
    ) -> Artifact:
        artifact = Artifact(
            name=name,
            payload=payload,
            metadata=metadata or {},
            producer=self.name,
        )
        self.artifact_store.append(artifact)
        self.logger.debug("Stored artifact '%s'", name)
        return artifact

    @abstractmethod
    def act(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent and return a context update."""

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        self.emit_event("agent.started", f"Agent '{self.name}' started")
        result = self.act(context)
        self.emit_event("agent.completed", f"Agent '{self.name}' completed", result=result)
        return result