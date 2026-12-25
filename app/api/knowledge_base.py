"""Knowledge Base CRUD and live RAG index management endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    get_kb_repo_dep,
    get_retriever_dep,
    get_settings_dep,
    verify_api_key,
)
from app.config import Settings
from app.models.schemas import (
    KBArticleCreate,
    KBArticleResponse,
    KBArticleUpdate,
    KBSearchRequest,
    KBSearchResponse,
    TicketCategory,
)
from app.repositories.kb_repo import KBRepository
from app.services.rag_engine import BaseRetriever

router = APIRouter(
    prefix="/kb",
    tags=["Knowledge Base & RAG"],
    dependencies=[Depends(verify_api_key)],
)


def _rebuild_index(kb_repo: KBRepository, retriever: BaseRetriever) -> int:
    articles = kb_repo.list_articles()
    return retriever.index_articles(articles)


@router.get(
    "",
    response_model=List[KBArticleResponse],
    summary="List or filter knowledge base articles",
)
def list_articles(
    category: Optional[TicketCategory] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=200),
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
) -> List[KBArticleResponse]:
    return kb_repo.list_articles(category=category, search=search)


@router.post(
    "/search",
    response_model=KBSearchResponse,
    summary="Run raw semantic/lexical RAG retrieval against the Knowledge Base",
)
def search_kb(
    payload: KBSearchRequest,
    settings: Settings = Depends(get_settings_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> KBSearchResponse:
    results = retriever.retrieve(
        query=payload.query,
        top_k=payload.top_k,
        min_score=settings.rag_min_score,
        category=payload.category.value if payload.category else None,
    )
    return KBSearchResponse(
        query=payload.query,
        results=results,
        total_indexed_chunks=retriever.chunk_count,
        total_indexed_articles=retriever.article_count,
    )


@router.post(
    "/reindex",
    summary="Force a full rebuild of the RAG TF-IDF search index",
)
def reindex_kb(
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> dict:
    chunks = _rebuild_index(kb_repo, retriever)
    return {
        "status": "reindexed",
        "articles": retriever.article_count,
        "chunks": chunks,
    }


@router.get(
    "/{article_id}",
    response_model=KBArticleResponse,
    summary="Get a single knowledge base article",
)
def get_article(
    article_id: str,
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
) -> KBArticleResponse:
    article = kb_repo.get_article(article_id)
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KB article '{article_id}' not found.",
        )
    return article


@router.post(
    "",
    response_model=KBArticleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a new knowledge base article and live-reindex RAG",
)
def create_article(
    payload: KBArticleCreate,
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> KBArticleResponse:
    try:
        article = kb_repo.create_article(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    _rebuild_index(kb_repo, retriever)
    return article


@router.put(
    "/{article_id}",
    response_model=KBArticleResponse,
    summary="Update a knowledge base article and live-reindex RAG",
)
def update_article(
    article_id: str,
    payload: KBArticleUpdate,
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> KBArticleResponse:
    updated = kb_repo.update_article(article_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KB article '{article_id}' not found.",
        )
    _rebuild_index(kb_repo, retriever)
    return updated


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge base article and live-reindex RAG",
)
def delete_article(
    article_id: str,
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> None:
    deleted = kb_repo.delete_article(article_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KB article '{article_id}' not found.",
        )
    _rebuild_index(kb_repo, retriever)
