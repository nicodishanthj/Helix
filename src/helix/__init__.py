"""Helix evergreen maintenance streamlined prototype."""

from __future__ import annotations

import logging
from pathlib import Path


def setup_helix_logging(level: int = logging.INFO, log_dir: Path | None = None) -> None:
    """Setup Helix logging configuration."""

    if log_dir is None:
        log_dir = Path.home() / ".helix" / "logs"

    log_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "helix.log"),
            logging.StreamHandler(),
        ],
    )

    logging.getLogger("helix.llm").setLevel(logging.DEBUG)
    logging.getLogger("helix.config").setLevel(logging.DEBUG)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)

    logging.info("Helix logging configured")


setup_helix_logging()


# Enhanced LLM components
try:  # pragma: no cover - optional enhanced configuration
    from helix.config.enhanced_llm_config import (  # type: ignore
        LLMConfig as EnhancedLLMConfig,
        SecureConfigStore,
    )
    from helix.llm.enhanced_client import (  # type: ignore
        ConnectionTestResult,
        create_llm_client as create_enhanced_llm_client,
    )
    ENHANCED_LLM_AVAILABLE = True
except ImportError:  # pragma: no cover - graceful fallback
    ENHANCED_LLM_AVAILABLE = False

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
    "setup_helix_logging",
]

if ENHANCED_LLM_AVAILABLE:
    __all__.extend(
        [
            "EnhancedLLMConfig",
            "SecureConfigStore",
            "create_enhanced_llm_client",
            "ConnectionTestResult",
        ]
    )