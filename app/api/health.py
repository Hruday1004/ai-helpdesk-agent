"""Health, readiness, and system metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_db_dep, get_kb_repo_dep, get_retriever_dep, get_settings_dep
from app.config import Settings
from app.database import Database
from app.repositories.kb_repo import KBRepository
from app.services.rag_engine import BaseRetriever

router = APIRouter(tags=["Health & Status"])


@router.get("/health", summary="Service liveness check")
def health_check(settings: Settings = Depends(get_settings_dep)) -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "llm_mode": "anthropic_rag" if settings.llm_enabled else "extractive_rag",
        "llm_model": settings.anthropic_model if settings.llm_enabled else None,
        "auth_enabled": bool(settings.api_key and settings.api_key.strip()),
    }


@router.get("/ready", summary="Service readiness check (DB & RAG index)")
def readiness_check(
    response: Response,
    db: Database = Depends(get_db_dep),
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
) -> dict:
    db_ok = db.ping()
    kb_articles = kb_repo.count_articles() if db_ok else 0
    indexed_chunks = retriever.chunk_count
    ready = db_ok and (kb_articles == 0 or indexed_chunks > 0)

    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if ready else "degraded",
        "database_ok": db_ok,
        "kb_articles": kb_articles,
        "indexed_articles": retriever.article_count,
        "indexed_chunks": indexed_chunks,
    }
