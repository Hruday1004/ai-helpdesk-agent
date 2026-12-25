"""RAG retrieval engine backed by Scikit-learn TF-IDF with chunking and title/tag boosting.

Designed behind the `BaseRetriever` abstraction so a future deployment can swap
in dense vector embeddings (e.g., pgvector, Qdrant, Chroma) with zero changes
to the support agent or API layer.
"""

from __future__ import annotations

import logging
import re
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.schemas import KBArticleResponse, RetrievedChunk

logger = logging.getLogger(__name__)


@dataclass
class _IndexedChunk:
    article_id: str
    title: str
    category: str
    tags: List[str]
    chunk_text: str
    searchable_text: str
    chunk_index: int


def _normalize_text(text: str) -> str:
    """Light normalization preserving technical tokens like error codes and acronyms."""
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    return cleaned


def _clean_overlap_tail(text: str, overlap: int) -> str:
    """Return a trailing slice starting cleanly at a paragraph or word boundary."""
    if overlap <= 0 or len(text) <= overlap:
        return ""
    candidate = text[-overlap:]
    # Prefer starting after a newline or sentence break, otherwise after the first whitespace.
    para_break = candidate.find("\n")
    if para_break != -1 and para_break < len(candidate) - 20:
        return candidate[para_break + 1 :].strip()
    space_break = candidate.find(" ")
    if space_break != -1 and space_break < len(candidate) - 10:
        return candidate[space_break + 1 :].strip()
    return candidate.strip()


def chunk_text(text: str, chunk_size: int = 1400, overlap: int = 120) -> List[str]:
    """Split long article content along paragraph boundaries without cutting mid-word."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    if not paragraphs:
        return []

    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if not current:
            current = para
        elif len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}"
        else:
            chunks.append(current)
            tail = _clean_overlap_tail(current, overlap)
            current = f"{tail}\n\n{para}" if tail else para

        # Handle an individual paragraph significantly larger than chunk_size on word boundaries
        while len(current) > chunk_size * 1.4:
            split_at = current.rfind(" ", 0, chunk_size)
            if split_at <= 0:
                split_at = chunk_size
            chunks.append(current[:split_at].rstrip())
            tail = _clean_overlap_tail(current[:split_at], overlap)
            rest = current[split_at:].lstrip()
            current = f"{tail} {rest}".strip() if tail else rest

    if current:
        chunks.append(current)

    return chunks


class BaseRetriever(ABC):
    """Abstract retriever interface for pluggable RAG backends."""

    @abstractmethod
    def index_articles(self, articles: Sequence[KBArticleResponse]) -> int:
        """Index knowledge base articles and return number of indexed chunks."""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        min_score: float = 0.08,
        category: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """Return top-matching chunks ordered by descending relevance score."""

    @property
    @abstractmethod
    def chunk_count(self) -> int:
        """Total number of indexed chunks."""

    @property
    @abstractmethod
    def article_count(self) -> int:
        """Total number of indexed articles."""


class TfidfRAGEngine(BaseRetriever):
    """Thread-safe Scikit-learn TF-IDF + cosine similarity RAG retriever."""

    def __init__(self, chunk_size: int = 700, chunk_overlap: int = 100) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._lock = threading.RLock()
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._matrix = None
        self._chunks: List[_IndexedChunk] = []
        self._article_count: int = 0

    @property
    def chunk_count(self) -> int:
        with self._lock:
            return len(self._chunks)

    @property
    def article_count(self) -> int:
        with self._lock:
            return self._article_count

    def index_articles(self, articles: Sequence[KBArticleResponse]) -> int:
        """Rebuild the TF-IDF matrix across all knowledge base articles."""
        chunks: List[_IndexedChunk] = []

        for article in articles:
            text_chunks = chunk_text(
                article.content,
                chunk_size=self.chunk_size,
                overlap=self.chunk_overlap,
            ) or [article.content.strip()]

            tags_str = " ".join(article.tags)
            for idx, body in enumerate(text_chunks):
                # Repeat title & tags gently so lexical matches on titles/tags carry higher weight.
                searchable = _normalize_text(
                    f"{article.title} {article.title} {tags_str} {tags_str} {article.category.value} {body}"
                )
                chunks.append(
                    _IndexedChunk(
                        article_id=article.id,
                        title=article.title,
                        category=article.category.value,
                        tags=list(article.tags),
                        chunk_text=body,
                        searchable_text=searchable,
                        chunk_index=idx,
                    )
                )

        with self._lock:
            self._chunks = chunks
            self._article_count = len(articles)
            if not chunks:
                self._vectorizer = None
                self._matrix = None
                return 0

            vectorizer = TfidfVectorizer(
                ngram_range=(1, 2),
                stop_words="english",
                sublinear_tf=True,
                lowercase=True,
                token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9_\-\./]*\b",
                min_df=1,
            )
            self._matrix = vectorizer.fit_transform([c.searchable_text for c in chunks])
            self._vectorizer = vectorizer

        logger.info(
            "RAG index built: %d articles -> %d chunks",
            len(articles),
            len(chunks),
        )
        return len(chunks)

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        min_score: float = 0.08,
        category: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """Find the most relevant knowledge base chunks for a query."""
        cleaned_query = _normalize_text(query)
        if not cleaned_query:
            return []

        with self._lock:
            if not self._vectorizer or self._matrix is None or not self._chunks:
                return []

            query_vec = self._vectorizer.transform([cleaned_query])
            raw_scores = cosine_similarity(query_vec, self._matrix).ravel()

            query_terms = set(re.findall(r"[a-z0-9]{2,}", cleaned_query.lower()))

            scored_indices: List[tuple[float, int]] = []
            for idx, base_score in enumerate(raw_scores):
                chunk = self._chunks[idx]
                if category and chunk.category != category:
                    continue

                score = float(base_score)

                # Light boost for exact tag matches (e.g., "vpn", "mfa", "phishing", "wifi")
                if query_terms and chunk.tags:
                    tag_tokens = {
                        tok
                        for tag in chunk.tags
                        for tok in re.findall(r"[a-z0-9]{2,}", tag.lower())
                    }
                    overlap_ratio = len(query_terms & tag_tokens) / max(len(query_terms), 1)
                    score = min(1.0, score + (0.12 * overlap_ratio))

                if score >= min_score:
                    scored_indices.append((score, idx))

            scored_indices.sort(key=lambda item: item[0], reverse=True)

            # Deduplicate overly repetitive chunks from the same article (allow up to 2 per article)
            per_article_counts: dict[str, int] = {}
            results: List[RetrievedChunk] = []
            for score, idx in scored_indices:
                chunk = self._chunks[idx]
                used = per_article_counts.get(chunk.article_id, 0)
                if used >= 2:
                    continue
                per_article_counts[chunk.article_id] = used + 1

                results.append(
                    RetrievedChunk(
                        article_id=chunk.article_id,
                        title=chunk.title,
                        category=chunk.category,
                        tags=chunk.tags,
                        chunk_text=chunk.chunk_text,
                        score=round(float(np.clip(score, 0.0, 1.0)), 4),
                        chunk_index=chunk.chunk_index,
                    )
                )
                if len(results) >= top_k:
                    break

            return results
