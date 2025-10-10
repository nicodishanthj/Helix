# Nova Scheduler

Nova Scheduler is a small demonstration of a job scheduling service inspired by
Celery workers. The example focuses on the orchestration logic: jobs are queued,
executed with retry semantics, and metrics are exposed in memory for dashboards.

## Running the scheduler

```bash
python scheduler.py
```

The script seeds a couple of recurring jobs and prints execution logs to STDOUT.
The implementation uses `asyncio` only, keeping the dependency footprint tiny
while still showing the moving pieces of a production-style scheduler.
