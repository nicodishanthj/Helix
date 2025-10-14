"""Retrieval Augmented Generation system primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence


@dataclass
class DocumentationSource:
    """Metadata about a documentation source stored in the knowledge base."""

    name: str
    category: str
    url: str
    version: Optional[str] = None


@dataclass
class RetrievalResult:
    """Represents a single result from the RAG system."""

    document_id: str
    content: str
    score: float
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class RetrievalRequest:
    """Parameters controlling retrieval from the knowledge base."""

    query: str
    top_k: int = 5
    filters: Dict[str, str] = field(default_factory=dict)


class VectorDatabase:
    """In-memory vector database simulation."""

    def __init__(self) -> None:
        self._embeddings: Dict[str, List[float]] = {}
        self._documents: Dict[str, RetrievalResult] = {}

    def index(self, document: RetrievalResult, embedding: Sequence[float]) -> None:
        self._documents[document.document_id] = document
        self._embeddings[document.document_id] = list(embedding)

    def search(self, query_embedding: Sequence[float], top_k: int) -> List[RetrievalResult]:
        results = []
        for doc_id, embedding in self._embeddings.items():
            score = 1 / (1 + _euclidean_distance(query_embedding, embedding))
            result = self._documents[doc_id]
            results.append(RetrievalResult(result.document_id, result.content, score, result.metadata))
        results.sort(key=lambda item: item.score, reverse=True)
        return results[:top_k]


def _euclidean_distance(a: Sequence[float], b: Sequence[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


class DocumentCollections:
    """Stores metadata about documentation corpora."""

    def __init__(self) -> None:
        self.sources: Dict[str, DocumentationSource] = {}

    def register(self, source: DocumentationSource) -> None:
        self.sources[source.name] = source

    def filter(self, **filters: str) -> Iterable[DocumentationSource]:
        for source in self.sources.values():
            if all(getattr(source, key) == value for key, value in filters.items() if hasattr(source, key)):
                yield source


class RetrievalSystem:
    """High-level retrieval interface built on top of the vector database."""

    def __init__(self, vector_db: VectorDatabase) -> None:
        self.vector_db = vector_db

    async def retrieve(self, *, embedding: Sequence[float], top_k: int) -> List[RetrievalResult]:
        return self.vector_db.search(embedding, top_k)


class RAGKnowledgeStore:
    """Tracks documentation sources and associated embeddings."""

    def __init__(self) -> None:
        self.collections = DocumentCollections()
        self.vector_db = VectorDatabase()
        self.cache: Dict[str, List[RetrievalResult]] = {}

    def add_document(self, result: RetrievalResult, embedding: Sequence[float], source: DocumentationSource) -> None:
        self.collections.register(source)
        self.vector_db.index(result, embedding)

    def cached_retrieve(self, request: RetrievalRequest, embedding: Sequence[float]) -> List[RetrievalResult]:
        cache_key = f"{request.query}:{request.top_k}:{sorted(request.filters.items())}"
        if cache_key in self.cache:
            return self.cache[cache_key]
        results = self.vector_db.search(embedding, request.top_k)
        self.cache[cache_key] = results
        return results


class RetrievalAugmentedGenerationSystem:
    """Convenience wrapper that integrates the knowledge store with agents."""

    def __init__(self, knowledge_store: RAGKnowledgeStore) -> None:
        self.knowledge_store = knowledge_store

    async def retrieve(self, request: RetrievalRequest) -> List[RetrievalResult]:
        embedding = self._embed_text(request.query)
        return self.knowledge_store.cached_retrieve(request, embedding)

    def _embed_text(self, text: str) -> List[float]:
        # Deterministic toy embedding for demonstration purposes.
        return [float(ord(char) % 32) / 31 for char in text][-32:]
