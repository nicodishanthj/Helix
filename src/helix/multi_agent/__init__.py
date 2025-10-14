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
)
from .plugins import AgentPlugin
from .monitoring import MetricsCollector, AgentMetricsSnapshot

__all__ = [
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
    "DiscoveryAgent",
    "DocumentGeneratorAgent",
    "DocumentationSource",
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
