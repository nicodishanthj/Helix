"""Lightweight, test-friendly subset of LangGraph primitives.

This module mirrors the tiny portion of the public API that Helix relies on
while keeping the dependency surface small for unit tests.  When the real
``langgraph`` package is installed this shim is ignored, but the behaviour is
compatible enough for our orchestrator to exercise declarative graph execution
locally.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Dict, List, Mapping, MutableMapping, Optional

from .checkpoint.memory import MemorySaver


END = "__END__"


class _GraphView:
    def __init__(self, edges: Mapping[str, List[str]]) -> None:
        self._edges = edges

    def draw_mermaid(self) -> str:
        lines = ["graph TD"]
        for src, targets in self._edges.items():
            for dst in targets:
                if dst == END:
                    dst_label = "END((END))"
                else:
                    dst_label = dst
                lines.append(f"    {src} --> {dst_label}")
        return "\n".join(lines)


class _CompiledGraph:
    def __init__(
        self,
        nodes: Mapping[str, Callable[[MutableMapping[str, Any]], Mapping[str, Any]]],
        edges: Mapping[str, List[str]],
        entry_point: str,
        checkpointer: MemorySaver,
    ) -> None:
        self._nodes = nodes
        self._edges = edges
        self._entry_point = entry_point
        self._checkpointer = checkpointer

    def invoke(
        self,
        state: MutableMapping[str, Any],
        *,
        config: Optional[Mapping[str, Mapping[str, str]]] = None,
    ) -> MutableMapping[str, Any]:
        thread_id = None
        if config:
            thread_id = config.get("configurable", {}).get("thread_id")
        if thread_id:
            checkpoint = self._checkpointer.get(thread_id)
            if checkpoint:
                state = dict(checkpoint)

        current = self._entry_point
        visited = set()
        while current and current != END:
            if current in visited:
                raise RuntimeError(f"Cycle detected at node '{current}'")
            visited.add(current)

            node = self._nodes[current]
            updates = node(state)
            new_state = dict(state)
            for key, value in updates.items():
                new_state[key] = value
            state = new_state

            next_nodes = self._edges.get(current, [])
            current = next_nodes[0] if next_nodes else END

        if thread_id:
            self._checkpointer.put(thread_id, state)

        return state


class StateGraph:
    """Minimal implementation of LangGraph's ``StateGraph``."""

    def __init__(self, state_type: Any) -> None:  # noqa: D401 - API parity with langgraph
        self._state_type = state_type
        self._nodes: Dict[str, Callable[[MutableMapping[str, Any]], Mapping[str, Any]]] = {}
        self._edges: Dict[str, List[str]] = defaultdict(list)
        self._entry_point: Optional[str] = None

    def add_node(self, name: str, fn: Callable[[MutableMapping[str, Any]], Mapping[str, Any]]) -> None:
        self._nodes[name] = fn

    def set_entry_point(self, name: str) -> None:
        self._entry_point = name

    def add_edge(self, start: str, end: str) -> None:
        self._edges[start].append(end)

    def compile(self, *, checkpointer: MemorySaver) -> _CompiledGraph:
        if not self._entry_point:
            raise ValueError("Entry point must be defined before compilation")
        return _CompiledGraph(self._nodes, self._edges, self._entry_point, checkpointer)

    # The real LangGraph exposes a ``get_graph`` helper used for rendering.
    def get_graph(self) -> _GraphView:
        return _GraphView(self._edges)


__all__ = [
    "END",
    "MemorySaver",
    "StateGraph",
]

