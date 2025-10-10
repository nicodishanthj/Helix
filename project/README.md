# Sample Projects

This directory contains lightweight reference implementations for the demo
applications that ship with the Helix control center. The projects are intentionally
minimal so they can act as fixtures for automated upgrade scenarios while remaining
readable in documentation and walkthroughs.

## Available projects

- **Atlas API** – Mock customer account service that exposes a REST-style HTTP API.
- **Nova Scheduler** – Task scheduler that simulates celery-style job orchestration.
- **Pulse Monitor** – Streaming telemetry processor for sensor data from IoT devices.

Each sub-directory includes runnable Python modules together with inline
documentation describing how the service works. They can be executed directly with
`python <module>.py` from the project root.