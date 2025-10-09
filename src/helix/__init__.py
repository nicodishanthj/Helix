"""Helix evergreen maintenance streamlined prototype."""

# Core orchestration
from helix.main import build_demo_orchestrator, run_demo

# WASM execution
from helix.controlpane.wasm_executor import (
    WasmExecutionResult,
    WasmExecutorError,
    wasm_executor,
)

# Control pane components
from helix.controlpane.orchestrator import (
    Orchestrator,
    UpgradeTask,
    TaskResult,
)

from helix.controlpane.policy_engine import (
    PolicyEngine,
    UpgradePolicy,
    RiskManagementPolicy,
    PolicyDecision,
)

from helix.controlpane.ui_state import (
    ControlPaneUIState,
    UploadSession,
    TaskProgress,
    WasmLogEntry,
    Suggestion,
)

# Agents
from helix.agents.discovery import DiscoveryAgent, RepositoryState
from helix.agents.analysis import AnalysisAgent, DependencyInsight
from helix.agents.execution import ExecutionAgent, TestResult

# Data stores
from helix.data.registry import ApplicationRegistry, ApplicationRecord
from helix.data.history import UpgradeHistory, UpgradeEvent

# Configuration
from helix.config.policy import (
    DEFAULT_UPGRADE_POLICY,
    DEFAULT_RISK_POLICY,
    auto_upgrade_window,
)

# Utilities
from helix.utils.logging import configure_logging

__all__ = [
    # Main entry points
    "build_demo_orchestrator",
    "run_demo",

    # WASM
    "wasm_executor",
    "WasmExecutionResult",
    "WasmExecutorError",

    # Control pane
    "Orchestrator",
    "UpgradeTask",
    "TaskResult",
    "PolicyEngine",
    "UpgradePolicy",
    "RiskManagementPolicy",
    "PolicyDecision",
    "ControlPaneUIState",
    "UploadSession",
    "TaskProgress",
    "WasmLogEntry",
    "Suggestion",

    # Agents
    "DiscoveryAgent",
    "RepositoryState",
    "AnalysisAgent",
    "DependencyInsight",
    "ExecutionAgent",
    "TestResult",

    # Data
    "ApplicationRegistry",
    "ApplicationRecord",
    "UpgradeHistory",
    "UpgradeEvent",

    # Config
    "DEFAULT_UPGRADE_POLICY",
    "DEFAULT_RISK_POLICY",
    "auto_upgrade_window",

    # Utilities
    "configure_logging",
]