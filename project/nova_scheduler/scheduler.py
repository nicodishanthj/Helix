"""Asyncio-based scheduler used as a demo project."""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Dict, List


JobHandler = Callable[["JobContext"], Awaitable[None]]


@dataclass
class JobContext:
    """Context object passed to job handlers during execution."""

    name: str
    attempt: int
    scheduler: "Scheduler"

    @property
    def metrics(self) -> Dict[str, int]:
        return self.scheduler.metrics


@dataclass
class ScheduledJob:
    name: str
    interval: float
    handler: JobHandler
    max_retries: int = 3
    jitter: float = 0.2
    next_run: float = field(default_factory=lambda: time.monotonic())

    def schedule_next(self) -> None:
        base = self.interval
        jitter = base * self.jitter * random.random()
        self.next_run = time.monotonic() + base + jitter


class Scheduler:
    """Very small cooperative scheduler for running background jobs."""

    def __init__(self) -> None:
        self._jobs: List[ScheduledJob] = []
        self.metrics: Dict[str, int] = {"runs": 0, "failures": 0, "retries": 0}

    def register(self, job: ScheduledJob) -> None:
        job.schedule_next()
        self._jobs.append(job)
        print(f"Registered job '{job.name}' with interval {job.interval}s")

    async def _run_job(self, job: ScheduledJob) -> None:
        attempt = 1
        while attempt <= job.max_retries:
            context = JobContext(name=job.name, attempt=attempt, scheduler=self)
            self.metrics["runs"] += 1
            try:
                print(f"→ Running job '{job.name}' (attempt {attempt})")
                await job.handler(context)
                print(f"✓ Job '{job.name}' completed")
                return
            except Exception as exc:  # pragma: no cover - demo logging
                self.metrics["failures"] += 1
                print(f"✗ Job '{job.name}' failed: {exc}")
                if attempt >= job.max_retries:
                    print(f"! Giving up on job '{job.name}' after {attempt} attempts")
                    return
                self.metrics["retries"] += 1
                backoff = 2**attempt
                print(f"↻ Retrying in {backoff}s")
                await asyncio.sleep(backoff)
                attempt += 1

    async def run_forever(self) -> None:
        print("Scheduler starting. Press Ctrl+C to exit.")
        try:
            while True:
                now = time.monotonic()
                due = [job for job in self._jobs if job.next_run <= now]
                if not due:
                    await asyncio.sleep(0.2)
                    continue

                for job in due:
                    job.schedule_next()
                    asyncio.create_task(self._run_job(job))
                await asyncio.sleep(0)
        except asyncio.CancelledError:  # pragma: no cover - interactive use
            pass


async def rotate_tokens(context: JobContext) -> None:
    await asyncio.sleep(0.2)
    if random.random() < 0.1:
        raise RuntimeError("token rotation service unavailable")
    context.metrics.setdefault("tokens_rotated", 0)
    context.metrics["tokens_rotated"] += 1


async def sweep_stale_sessions(context: JobContext) -> None:
    await asyncio.sleep(0.1)
    removed = random.randint(2, 10)
    context.metrics.setdefault("sessions_pruned", 0)
    context.metrics["sessions_pruned"] += removed
    print(f"   pruned {removed} stale sessions")


async def collect_metrics(context: JobContext) -> None:
    await asyncio.sleep(0.05)
    context.metrics.setdefault("metrics_samples", 0)
    context.metrics["metrics_samples"] += 1


async def main() -> None:
    scheduler = Scheduler()
    scheduler.register(ScheduledJob("rotate-tokens", interval=15, handler=rotate_tokens))
    scheduler.register(ScheduledJob("sweep-sessions", interval=10, handler=sweep_stale_sessions))
    scheduler.register(ScheduledJob("collect-metrics", interval=5, handler=collect_metrics, jitter=0.1))

    await scheduler.run_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nScheduler stopped.")