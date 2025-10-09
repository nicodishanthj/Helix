"""Enhanced demo showing WASM testing and approval workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helix.agents.analysis import AnalysisAgent, DependencyInsight
from helix.agents.continuous_test_agent import (
    ContinuousTestAgent,
    ContinuousTestConfig,
)
from helix.agents.discovery import DiscoveryAgent, RepositoryState
from helix.agents.execution import ExecutionAgent, TestResult
from helix.config.policy import DEFAULT_RISK_POLICY, DEFAULT_UPGRADE_POLICY
from helix.controlpane.enhanced_ui_state import EnhancedControlPaneUIState
from helix.controlpane.orchestrator import Orchestrator, UpgradeTask
from helix.controlpane.policy_engine import PolicyEngine
from helix.data.change_history import ChangeHistoryDatabase
from helix.data.history import UpgradeEvent, UpgradeHistory
from helix.data.registry import ApplicationRecord, ApplicationRegistry
from helix.utils.logging import configure_logging


def build_enhanced_orchestrator(
        test_agent: ContinuousTestAgent,
) -> Orchestrator:
    """Construct orchestrator with continuous testing agent."""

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

    return Orchestrator([discovery, analysis, execution, test_agent])


def run_wasm_demo(wasm_module_path: str) -> None:
    """Run demo with full WASM testing and approval workflow.

    Args:
        wasm_module_path: Path to the WebAssembly module for testing
    """

    logger = configure_logging()
    logger.info("Starting Helix demo with WASM testing")

    # Initialize components
    history_db = ChangeHistoryDatabase()

    test_config = ContinuousTestConfig(
        wasm_module_path=Path(wasm_module_path),
        auto_test_on_change=True,
        require_all_tests_pass=True,
    )

    test_agent = ContinuousTestAgent(test_config, history_db)

    ui_state = EnhancedControlPaneUIState(
        test_agent=test_agent,
        history_db=history_db,
    )

    orchestrator = build_enhanced_orchestrator(test_agent)

    registry = ApplicationRegistry()
    registry.register(
        ApplicationRecord(
            name="payments",
            repository_url="https://example.com/payments.git",
            owner="payments-team",
        )
    )

    upgrade_history = UpgradeHistory()
    policy_engine = PolicyEngine(DEFAULT_UPGRADE_POLICY, DEFAULT_RISK_POLICY)

    # === STEP 1: Propose a code change ===
    logger.info("=" * 60)
    logger.info("STEP 1: Proposing code change")
    logger.info("=" * 60)

    original_code = """
def process_payment(amount, currency):
    if currency not in ['USD', 'EUR']:
        raise ValueError('Invalid currency')
    return amount * 1.0
"""

    modified_code = """
def process_payment(amount, currency):
    supported_currencies = ['USD', 'EUR', 'GBP', 'JPY']
    if currency not in supported_currencies:
        raise ValueError(f'Invalid currency: {currency}')

    # Apply exchange rate
    rates = {'USD': 1.0, 'EUR': 0.85, 'GBP': 0.73, 'JPY': 110.0}
    return amount * rates[currency]
"""

    change_entry = ui_state.propose_code_change(
        change_id="change-001",
        application="payments",
        component="payment_processor",
        original_code=original_code,
        modified_code=modified_code,
        reason="Add support for GBP and JPY currencies",
        change_type="upgrade",
        severity="medium",
        proposed_by="analysis_agent",
        tags=["currency", "internationalization"],
    )

    logger.info(
        "Proposed change: %s (status=%s)",
        change_entry.change_id,
        change_entry.approval_status,
    )

    # === STEP 2: Run discovery and analysis ===
    logger.info("=" * 60)
    logger.info("STEP 2: Running discovery and analysis")
    logger.info("=" * 60)

    tasks = [
        UpgradeTask("1", "payments", {"type": "discover"}),
        UpgradeTask("2", "payments", {"type": "analyze"}),
    ]

    for task in tasks:
        result = orchestrator.schedule(task)
        logger.info(
            "Task %s: status=%s, details=%s",
            result.task_id,
            result.status,
            "; ".join(result.messages),
        )

    # === STEP 3: Run continuous tests ===
    logger.info("=" * 60)
    logger.info("STEP 3: Running continuous tests")
    logger.info("=" * 60)

    test_task = UpgradeTask(
        "3",
        "payments",
        {"type": "continuous_test", "change_id": "change-001"},
    )

    test_result = orchestrator.schedule(test_task)
    logger.info(
        "Test result: status=%s, details=%s",
        test_result['status'],
        "; ".join(test_result['messages']),
    )

    # Get test summary
    summary = test_agent.get_test_summary("change-001")
    logger.info("Test summary: %s", summary)

    # === STEP 4: Review and approve change ===
    logger.info("=" * 60)
    logger.info("STEP 4: Reviewing pending approvals")
    logger.info("=" * 60)

    pending = list(ui_state.get_pending_approvals())
    logger.info("Pending approvals: %d", len(pending))

    for entry in pending:
        logger.info(
            "  - %s: %s (tests: %d/%d passed)",
            entry.change_id,
            entry.reason,
            entry.tests_passed,
            entry.total_tests_run,
        )

    # Policy decision
    decision = policy_engine.evaluate_candidate(
        candidate_version="3.11",
        release_date=datetime.now(timezone.utc),
        risk_score=0.02,
        pending_upgrades=1,
    )

    logger.info(
        "Policy decision: approved=%s, review=%s",
        decision.approved,
        decision.requires_manual_review,
    )

    # Approve the change if tests passed
    if change_entry.tests_passed > 0:
        logger.info("=" * 60)
        logger.info("STEP 5: Approving change")
        logger.info("=" * 60)

        try:
            approved_entry = ui_state.approve_code_change(
                "change-001",
                approved_by="operations_team",
            )
            logger.info(
                "Change approved: %s at %s",
                approved_entry.change_id,
                approved_entry.approved_at,
            )

            # Deploy the change
            if approved_entry.is_safe_to_deploy:
                logger.info("=" * 60)
                logger.info("STEP 6: Deploying change")
                logger.info("=" * 60)

                deployed_entry = ui_state.deploy_change("change-001")
                logger.info(
                    "Change deployed: %s at %s",
                    deployed_entry.change_id,
                    deployed_entry.deployed_at,
                )

                # Record in upgrade history
                upgrade_history.add(
                    UpgradeEvent(
                        application="payments",
                        component="payment_processor",
                        from_version="1.0",
                        to_version="1.1",
                        timestamp=datetime.now(timezone.utc),
                        status="success",
                    )
                )

        except ValueError as exc:
            logger.error("Approval failed: %s", exc)

    # === STEP 7: Statistics ===
    logger.info("=" * 60)
    logger.info("STEP 7: Final statistics")
    logger.info("=" * 60)

    stats = ui_state.get_statistics("payments")
    logger.info("Change statistics:")
    for key, value in stats.items():
        logger.info("  %s: %s", key, value)

    # Display logs
    logger.info("=" * 60)
    logger.info("Recent WASM logs:")
    logger.info("=" * 60)

    for log_entry in list(ui_state.logs())[-5:]:
        logger.info(
            "[%s] %s: %s",
            log_entry.level.upper(),
            log_entry.message,
            log_entry.context or "",
        )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python demo_with_wasm_testing.py <path_to_wasm_module>")
        print("\nExample:")
        print("  python demo_with_wasm_testing.py ./test_runner.wasm")
        sys.exit(1)

    run_wasm_demo(sys.argv[1])