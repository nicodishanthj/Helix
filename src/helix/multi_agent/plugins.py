"""Plugin architecture for customizing agent behavior."""

from __future__ import annotations

from typing import Protocol


class AgentPlugin(Protocol):
    """Protocol for agent plugins.

    Plugins can register hooks that are invoked when tasks start or finish.
    The protocol keeps the implementation lightweight but extensible.
    """

    def register_hooks(self, agent: "BaseHelixAgent") -> None:  # pragma: no cover - interface
        """Register plugin hooks on the provided agent."""

    def on_task_start(self, task: dict) -> None:  # pragma: no cover - interface
        """Called before task processing."""

    def on_task_complete(self, task: dict, result: dict) -> None:  # pragma: no cover - interface
        """Called after task completion."""


from .agents import BaseHelixAgent  # imported lazily to avoid circular dependency
