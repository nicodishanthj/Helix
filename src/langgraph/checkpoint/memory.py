"""In-memory checkpointing primitive compatible with LangGraph."""

from __future__ import annotations

from typing import Any, Dict, MutableMapping, Optional


class MemorySaver:
    """Drop-in replacement for ``langgraph.checkpoint.memory.MemorySaver``."""

    def __init__(self) -> None:
        self._storage: Dict[str, MutableMapping[str, Any]] = {}

    def put(self, thread_id: str, state: MutableMapping[str, Any]) -> None:
        self._storage[thread_id] = dict(state)

    def get(self, thread_id: str) -> Optional[MutableMapping[str, Any]]:
        stored = self._storage.get(thread_id)
        return dict(stored) if stored is not None else None


__all__ = ["MemorySaver"]

