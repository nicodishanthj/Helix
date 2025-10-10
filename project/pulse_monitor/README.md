# Pulse Monitor

Pulse Monitor represents a lightweight telemetry processor for IoT sensors.
The sample ingests synthetic readings, calculates rolling statistics, and raises
alerts when the signal drifts outside of expected ranges.

## Running the monitor

```bash
python monitor.py
```

The script continuously prints processed batches of sensor readings. It is
designed to resemble the streaming pipelines Helix would supervise in the real
system.