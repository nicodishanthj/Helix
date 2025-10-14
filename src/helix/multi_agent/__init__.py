"""High-level multi-agent architecture for the Helix system."""

from .background import BackgroundAgent
from .state import AgentState, AgentStatus, AgentMetrics
from .message_bus import Message, MessageBus
from .coordination import CoordinationEngine, CoordinationStrategy
from .coordinator import AgentCoordinator
from .rag import (
    RAGKnowledgeStore,
    RetrievalAugmentedGenerationSystem,
    DocumentationSource,
    RetrievalRequest,
    RetrievalResult,
)
from .agents import (
    AgentOutputValidator,
    AgentValidationError,
    BaseHelixAgent,
    DiscoveryAgent,
    CriticAgent,
    ReviewAgent,
    SuggestionAgent,
    ConsolidationAgent,
    CodeRewriteAgent,
    KnowledgeBaseMaintainerAgent,
    DocumentGeneratorAgent,
    TestGenerationAgent,
    ValidationAgent,
    FieldRule,
)
from .plugins import AgentPlugin
from .monitoring import MetricsCollector, AgentMetricsSnapshot

__all__ = [
    "AgentCoordinator",
    "AgentMetrics",
    "AgentMetricsSnapshot",
    "AgentOutputValidator",
    "AgentPlugin",
    "AgentState",
    "AgentStatus",
    "AgentValidationError",
    "BackgroundAgent",
    "BaseHelixAgent",
    "CodeRewriteAgent",
    "ConsolidationAgent",
    "CoordinationEngine",
    "CoordinationStrategy",
    "CriticAgent",
    "DiscoveryAgent",
    "DocumentGeneratorAgent",
    "DocumentationSource",
    "FieldRule",
    "KnowledgeBaseMaintainerAgent",
    "Message",
    "MessageBus",
    "RAGKnowledgeStore",
    "RetrievalAugmentedGenerationSystem",
    "RetrievalRequest",
    "RetrievalResult",
    "ReviewAgent",
    "SuggestionAgent",
    "TestGenerationAgent",
    "ValidationAgent",
    "MetricsCollector",
]
