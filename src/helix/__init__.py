"""Helix evergreen maintenance streamlined prototype."""

from __future__ import annotations

# Setup logging first
from pathlib import Path

from helix.utils.proper_logging import setup_logging, get_logger

_log_dir = Path.home() / ".helix" / "logs"
setup_logging(level="INFO", log_file=_log_dir / "helix.log", console=True)

_logger = get_logger(__name__)
_logger.info("Helix initialized")

import importlib
import importlib.util
from typing import Any, Optional

from helix.main import build_demo_orchestrator, run_demo
from helix.controlpane.wasm_executor import (
    WasmExecutionResult,
    WasmExecutorError,
    wasm_executor,
)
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
from helix.agents.discovery import DiscoveryAgent, RepositoryState
from helix.agents.analysis import AnalysisAgent, DependencyInsight
from helix.agents.execution import ExecutionAgent, TestResult
from helix.multi_agent import (
    AgentCoordinator,
    AgentMetrics,
    AgentMetricsSnapshot,
    AgentPlugin,
    AgentState,
    AgentStatus,
    BackgroundAgent,
    BaseHelixAgent,
    CodeRewriteAgent,
    ConsolidationAgent,
    CoordinationEngine,
    CoordinationStrategy,
    CriticAgent,
    DiscoveryAgent as AdvancedDiscoveryAgent,
    DocumentGeneratorAgent,
    DocumentationSource,
    KnowledgeBaseMaintainerAgent,
    Message as AgentMessage,
    MessageBus,
    MetricsCollector,
    RAGKnowledgeStore,
    RetrievalAugmentedGenerationSystem,
    RetrievalRequest,
    RetrievalResult,
    ReviewAgent,
    SuggestionAgent,
    TestGenerationAgent,
    ValidationAgent,
)
from helix.data.registry import ApplicationRegistry, ApplicationRecord
from helix.data.history import UpgradeHistory, UpgradeEvent
from helix.config.policy import (
    DEFAULT_UPGRADE_POLICY,
    DEFAULT_RISK_POLICY,
    auto_upgrade_window,
)

_ENHANCED_CONFIG_SPEC = importlib.util.find_spec("helix.config.enhanced_llm_config")
_ENHANCED_CLIENT_SPEC = importlib.util.find_spec("helix.llm.enhanced_client")

EnhancedLLMConfig: Optional[Any]
SecureConfigStore: Optional[Any]
ConnectionTestResult: Optional[Any]
create_enhanced_llm_client: Optional[Any]

if _ENHANCED_CONFIG_SPEC and _ENHANCED_CLIENT_SPEC:
    enhanced_config_module = importlib.import_module("helix.config.enhanced_llm_config")
    enhanced_client_module = importlib.import_module("helix.llm.enhanced_client")
    EnhancedLLMConfig = getattr(enhanced_config_module, "LLMConfig", None)
    SecureConfigStore = getattr(enhanced_config_module, "SecureConfigStore", None)
    ConnectionTestResult = getattr(enhanced_client_module, "ConnectionTestResult", None)
    create_enhanced_llm_client = getattr(enhanced_client_module, "create_llm_client", None)
    ENHANCED_LLM_AVAILABLE = all(
        value is not None
        for value in (
            EnhancedLLMConfig,
            SecureConfigStore,
            ConnectionTestResult,
            create_enhanced_llm_client,
        )
    )
else:
    EnhancedLLMConfig = None
    SecureConfigStore = None
    ConnectionTestResult = None
    create_enhanced_llm_client = None
    ENHANCED_LLM_AVAILABLE = False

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

    # Legacy agents
    "DiscoveryAgent",
    "RepositoryState",
    "AnalysisAgent",
    "DependencyInsight",
    "ExecutionAgent",
    "TestResult",

    # Multi-agent architecture
    "AgentCoordinator",
    "AgentMetrics",
    "AgentMetricsSnapshot",
    "AgentPlugin",
    "AgentState",
    "AgentStatus",
    "BackgroundAgent",
    "BaseHelixAgent",
    "CodeRewriteAgent",
    "ConsolidationAgent",
    "CoordinationEngine",
    "CoordinationStrategy",
    "CriticAgent",
    "AdvancedDiscoveryAgent",
    "DocumentGeneratorAgent",
    "DocumentationSource",
    "KnowledgeBaseMaintainerAgent",
    "AgentMessage",
    "MessageBus",
    "MetricsCollector",
    "RAGKnowledgeStore",
    "RetrievalAugmentedGenerationSystem",
    "RetrievalRequest",
    "RetrievalResult",
    "ReviewAgent",
    "SuggestionAgent",
    "TestGenerationAgent",
    "ValidationAgent",

    # Data
    "ApplicationRegistry",
    "ApplicationRecord",
    "UpgradeHistory",
    "UpgradeEvent",

    # Config
    "DEFAULT_UPGRADE_POLICY",
    "DEFAULT_RISK_POLICY",
    "auto_upgrade_window",

    # Logging utilities
    "setup_logging",
    "get_logger",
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

__all__.append("ENHANCED_LLM_AVAILABLE")
