"""Shared FastAPI dependencies and optional API key authentication."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import Settings
from app.database import Database
from app.repositories.chat_repo import ChatRepository
from app.repositories.kb_repo import KBRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.user_repo import UserRepository
from app.services.auth_service import AuthService
from app.services.chatbot_service import ChatbotService
from app.services.rag_engine import BaseRetriever
from app.services.support_agent import SupportAgentService
from app.services.triage_service import TriageService


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db_dep(request: Request) -> Database:
    return request.app.state.db


def get_kb_repo_dep(request: Request) -> KBRepository:
    return request.app.state.kb_repo


def get_ticket_repo_dep(request: Request) -> TicketRepository:
    return request.app.state.ticket_repo


def get_retriever_dep(request: Request) -> BaseRetriever:
    return request.app.state.retriever


def get_triage_dep(request: Request) -> TriageService:
    return request.app.state.triage_service


def get_agent_dep(request: Request) -> SupportAgentService:
    return request.app.state.agent_service


def get_chat_repo_dep(request: Request) -> ChatRepository:
    return request.app.state.chat_repo


def get_chatbot_dep(request: Request) -> ChatbotService:
    return request.app.state.chatbot_service


def get_user_repo_dep(request: Request) -> UserRepository:
    return request.app.state.user_repo


def get_auth_service_dep(request: Request) -> AuthService:
    return request.app.state.auth_service


def verify_api_key(
    settings: Settings = Depends(get_settings_dep),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
) -> None:
    """Enforce X-API-Key header only when API_KEY is configured in environment."""
    expected = (settings.api_key or "").strip()
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )
