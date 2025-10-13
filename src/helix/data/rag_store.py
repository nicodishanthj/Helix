"""Lightweight in-memory RAG store with vector similarity."""

from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

logger = logging.getLogger(__name__)


@dataclass
class KnowledgeDocument:
    title: str
    content: str
    tags: List[str]


class RAGStore:
    """Provides naive keyword and vector based retrieval for knowledge docs."""

    def __init__(self) -> None:
        self._documents: Dict[str, KnowledgeDocument] = {}
        self._embeddings: Dict[str, Counter[str]] = {}

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return re.findall(r"\b\w+\b", text.lower())

    @staticmethod
    def _cosine_similarity(a: Counter[str], b: Counter[str]) -> float:
        if not a or not b:
            return 0.0

        intersection = set(a.keys()) & set(b.keys())
        numerator = sum(a[token] * b[token] for token in intersection)

        sum1 = sum(value * value for value in a.values())
        sum2 = sum(value * value for value in b.values())
        denominator = math.sqrt(sum1) * math.sqrt(sum2)
        if not denominator:
            return 0.0
        return numerator / denominator

    def add(self, document: KnowledgeDocument) -> None:
        self._documents[document.title] = document
        combined = document.content + " " + " ".join(document.tags)
        self._embeddings[document.title] = Counter(self._tokenize(combined))
        logger.debug("Document added to RAG store", extra={"title": document.title})

    def similarity_search(
        self, query: str, *, top_k: int = 5, min_score: float = 0.1
    ) -> List[Tuple[KnowledgeDocument, float]]:
        query_embedding = Counter(self._tokenize(query))
        scored: List[Tuple[KnowledgeDocument, float]] = []

        for title, document in self._documents.items():
            embedding = self._embeddings.get(title, Counter())
            score = self._cosine_similarity(query_embedding, embedding)
            if score >= min_score:
                scored.append((document, score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def search(self, keyword: str) -> Iterable[KnowledgeDocument]:
        keyword_lower = keyword.lower().strip()
        if not keyword_lower:
            return tuple(self._documents.values())

        # First perform similarity search for richer ranking
        ranked = self.similarity_search(keyword_lower, top_k=len(self._documents), min_score=0.0)
        if ranked:
            return (doc for doc, score in ranked if score > 0)

        # Fallback to simple keyword filtering for compatibility
        return (
            doc
            for doc in self._documents.values()
            if keyword_lower in doc.content.lower()
            or any(keyword_lower in tag.lower() for tag in doc.tags)
        )
