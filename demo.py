"""Runnable demo showcasing the Helix workflow prototype."""

from __future__ import annotations

from helix import (
    ConfigLoader,
    Orchestrator,
    configure_logging,
)


def predicate_always_continue(event):
    return event.type == "agent.completed" and event.data.get("agent") == "discovery"


def predicate_finish_after_execution(event):
    return event.type == "agent.completed" and event.data.get("agent") == "analysis"


def main() -> None:
    configure_logging()
    loader = ConfigLoader()
    config = loader.load(
        overrides={
            "agents": {
                "discovery": {"name": "discovery"},
                "analysis": {"name": "analysis"},
                "execution": {"name": "execution"},
            },
            "policies": {
                "continue_to_analysis": {
                    "predicate": "discovery_completed",
                    "next_agent": "analysis",
                },
                "continue_to_execution": {
                    "predicate": "analysis_completed",
                    "next_agent": "execution",
                },
                "stop_after_execution": {
                    "predicate": "execution_completed",
                },
            },
        }
    )

    predicates = {
        "discovery_completed": predicate_always_continue,
        "analysis_completed": predicate_finish_after_execution,
        "execution_completed": lambda event: event.data.get("agent") == "execution",
    }

    orchestrator = Orchestrator.from_config(config, predicates)
    final_context = orchestrator.run({"scope": "demo"})
    print("Final context:", final_context)
    print("Events emitted:", len(orchestrator.event_store.events))
    print("Artifacts created:", len(orchestrator.artifact_store.artifacts))


if __name__ == "__main__":
    main()