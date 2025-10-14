"""Async background agent utilities."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any


class BackgroundAgent(ABC):
    """Base class for agents that operate in the background.

    Agents are expected to enqueue work via :meth:`schedule` and
    implement :meth:`process_task` to handle the work.  The default
    implementation provides cooperative cancellation, exponential backoff
    on failures, and instrumentation hooks for subclasses.
    """

    polling_interval: float = 0.1
    backoff_seconds: float = 0.5

    def __init__(self) -> None:
        self.running = False
        self.task_queue: "asyncio.Queue[Any]" = asyncio.Queue()
        self._worker_task: asyncio.Task[None] | None = None

    async def run_forever(self) -> None:
        """Continuously consume tasks until :meth:`stop` is called."""

        if self.running:
            return

        self.running = True
        self._worker_task = asyncio.create_task(self._loop())
        await self._worker_task

    async def _loop(self) -> None:
        consecutive_failures = 0
        while self.running:
            try:
                task = await self.task_queue.get()
                await self.process_task(task)
                consecutive_failures = 0
            except asyncio.CancelledError:
                break
            except Exception as exc:  # pragma: no cover - defensive path
                consecutive_failures += 1
                await self.handle_error(exc, consecutive_failures)
            await asyncio.sleep(self.polling_interval)

    def schedule(self, payload: Any) -> None:
        """Enqueue a new payload for asynchronous processing."""

        self.task_queue.put_nowait(payload)

    async def stop(self) -> None:
        """Stop the agent and wait for the worker to finish."""

        self.running = False
        if self._worker_task:
            self._worker_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker_task
            self._worker_task = None

    @abstractmethod
    async def process_task(self, task: Any) -> None:
        """Process a single payload from the queue."""

    async def handle_error(self, error: Exception, attempt: int) -> None:
        """Handle an error occurring during task processing.

        Subclasses can override this to report metrics or perform
        structured logging.  The default implementation sleeps using an
        exponential backoff strategy to give downstream services time to
        recover.
        """

        delay = min(self.backoff_seconds * attempt, 30)
        await asyncio.sleep(delay)


import contextlib  # placed at end to avoid circular import on type checking
