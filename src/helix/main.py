"""Streamlined demo wiring for Helix agents."""

from __future__ import annotations

from datetime import datetime, timezone  # Add timezone import

from helix.agents.analysis import AnalysisAgent, DependencyInsight
from helix.agents.discovery import DiscoveryAgent, RepositoryState
from helix.agents.execution import ExecutionAgent, TestResult
from helix.config.policy import DEFAULT_RISK_POLICY, DEFAULT_UPGRADE_POLICY
from helix.controlpane.orchestrator import Orchestrator, TaskResult, UpgradeTask
from helix.controlpane.policy_engine import PolicyEngine
from helix.data.history import UpgradeEvent, UpgradeHistory
from helix.data.registry import ApplicationRecord, ApplicationRegistry
from helix.utils.logging import configure_logging


def build_demo_orchestrator() -> Orchestrator:
    """Construct a minimal orchestrator with example agents."""

    discovery = DiscoveryAgent(
        [
            RepositoryState(
                name="payments",
                python_version="3.10",
                dependencies=["django", "requests"],
            )
        ]
    )

    analysis = AnalysisAgent(
        {
            "payments": [
                DependencyInsight("django", "4.1", "4.2"),
                DependencyInsight("requests", "2.31.0", "2.31.0"),
            ]
        }
    )

    execution = ExecutionAgent(
        [
            TestResult("unit", True),
            TestResult("integration", True),
        ]
    )

    return Orchestrator([discovery, analysis, execution])


def run_demo() -> None:
    """Run a single pass through the orchestrator and policy engine."""

    logger = configure_logging()
    orchestrator = build_demo_orchestrator()

    registry = ApplicationRegistry()
    registry.register(
        ApplicationRecord(
            name="payments", repository_url="https://example.com/payments.git", owner="payments-team"
        )
    )

    history = UpgradeHistory()
    policy_engine = PolicyEngine(DEFAULT_UPGRADE_POLICY, DEFAULT_RISK_POLICY)

    tasks = [
        UpgradeTask("1", "payments", {"type": "discover"}),
        UpgradeTask("2", "payments", {"type": "analyze"}),
        UpgradeTask("3", "payments", {"type": "execute"}),
    ]

    for task in tasks:
        result = orchestrator.schedule(task)
        _log_result(logger, result)

    decision = policy_engine.evaluate_candidate(
        candidate_version="3.11",
        release_date=datetime.now(timezone.utc),  # Changed from datetime.utcnow()
        risk_score=0.02,
        pending_upgrades=1,
    )
    logger.info("policy decision: approved=%s, review=%s", decision.approved, decision.requires_manual_review)

    history.add(
        UpgradeEvent(
            application="payments",
            component="python",
            from_version="3.10",
            to_version="3.11",
            timestamp=datetime.now(timezone.utc),  # Changed from datetime.utcnow()
            status="success",
        )
    )

    logger.info("upgrade history count=%s", len(tuple(history.list("payments"))))


def _log_result(logger, result: TaskResult) -> None:
    logger.info("task %s status=%s details=%s", result.task_id, result.status, "; ".join(result.messages))


if __name__ == "__main__":
    run_demo()