"""Lightweight in-memory RAG store placeholder."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List


@dataclass
class KnowledgeDocument:
    title: str
    content: str
    tags: List[str]


class RAGStore:
    """Provides naive keyword based retrieval for knowledge docs."""

    def __init__(self) -> None:
        self._documents: Dict[str, KnowledgeDocument] = {}

    def add(self, document: KnowledgeDocument) -> None:
        self._documents[document.title] = document

    def search(self, keyword: str) -> Iterable[KnowledgeDocument]:
        keyword_lower = keyword.lower()
        return (
            doc
            for doc in self._documents.values()
            if keyword_lower in doc.content.lower()
            or any(keyword_lower in tag.lower() for tag in doc.tags)
        )