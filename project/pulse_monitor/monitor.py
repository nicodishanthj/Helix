"""Streaming telemetry demo used by the Helix dashboard."""

from __future__ import annotations

import asyncio
import random
import statistics
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from typing import Deque, Dict, Optional


@dataclass
class SensorReading:
    sensor_id: str
    value: float
    timestamp: datetime


class SensorStream:
    """Produces synthetic sensor readings with controllable drift."""

    def __init__(self, sensor_id: str, baseline: float, interval: float = 0.3) -> None:
        self.sensor_id = sensor_id
        self.baseline = baseline
        self.interval = interval
        self._drift = 0.0

    def induce_drift(self, magnitude: float) -> None:
        self._drift = magnitude

    async def pump(self, queue: asyncio.Queue[SensorReading]) -> None:
        value = self.baseline
        while True:
            noise = random.uniform(-0.8, 0.8)
            value += noise + self._drift
            reading = SensorReading(self.sensor_id, round(value, 2), datetime.utcnow())
            await queue.put(reading)
            await asyncio.sleep(self.interval)


class PulseMonitor:
    """Aggregates readings and raises alerts for anomalous drift."""

    def __init__(self, window: int = 25, alert_threshold: float = 3.0) -> None:
        self.window = window
        self.alert_threshold = alert_threshold
        self._history: Dict[str, Deque[float]] = defaultdict(lambda: deque(maxlen=window))

    def update(self, reading: SensorReading) -> Optional[str]:
        history = self._history[reading.sensor_id]
        history.append(reading.value)
        if len(history) < self.window:
            return None

        mean = statistics.fmean(history)
        stdev = statistics.pstdev(history) or 1.0
        z_score = abs(reading.value - mean) / stdev
        if z_score > self.alert_threshold:
            return (
                f"sensor {reading.sensor_id} drift detected: "
                f"value={reading.value:.2f} z-score={z_score:.2f}"
            )
        return None

    def summarise(self, sensor_id: str) -> Dict[str, float]:
        history = self._history[sensor_id]
        return {
            "count": float(len(history)),
            "min": min(history) if history else 0.0,
            "max": max(history) if history else 0.0,
            "avg": statistics.fmean(history) if history else 0.0,
        }


async def monitor_streams() -> None:
    queue: asyncio.Queue[SensorReading] = asyncio.Queue()
    sensors = [
        SensorStream("alpha", baseline=42.0, interval=0.4),
        SensorStream("beta", baseline=65.0, interval=0.5),
        SensorStream("gamma", baseline=55.0, interval=0.45),
    ]
    # Introduce a slow drift on the gamma sensor to showcase alerting.
    sensors[-1].induce_drift(0.12)

    monitor = PulseMonitor(window=20, alert_threshold=2.5)

    async def consumer() -> None:
        batch: Dict[str, int] = defaultdict(int)
        while True:
            reading = await queue.get()
            batch[reading.sensor_id] += 1
            alert = monitor.update(reading)
            if alert:
                print(f"! ALERT: {alert}")

            if sum(batch.values()) >= 12:
                print("— Batch summary —")
                for sensor_id in sorted(batch):
                    stats = monitor.summarise(sensor_id)
                    print(
                        f"  {sensor_id}: count={int(stats['count'])} avg={stats['avg']:.2f} "
                        f"range=({stats['min']:.2f}, {stats['max']:.2f})"
                    )
                batch.clear()
            queue.task_done()

    async def producer(stream: SensorStream) -> None:
        await stream.pump(queue)

    consumer_task = asyncio.create_task(consumer())
    producer_tasks = [asyncio.create_task(producer(stream)) for stream in sensors]

    await asyncio.gather(consumer_task, *producer_tasks)


if __name__ == "__main__":
    try:
        asyncio.run(monitor_streams())
    except KeyboardInterrupt:
        print("\nPulse monitor stopped.")