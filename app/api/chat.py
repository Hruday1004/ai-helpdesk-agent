"""Multi-turn Customer Support Chatbot REST endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_chat_repo_dep, get_chatbot_dep, verify_api_key
from app.models.schemas import (
    ChatReplyResponse,
    ChatRequest,
    ChatSessionDetail,
    ChatSessionSummary,
)
from app.repositories.chat_repo import ChatRepository
from app.services.chatbot_service import ChatbotService

router = APIRouter(
    prefix="/chat",
    tags=["Customer Support Chatbot"],
    dependencies=[Depends(verify_api_key)],
)


@router.post(
    "/message",
    response_model=ChatReplyResponse,
    summary="Send a message to the conversational guidance chatbot",
)
def send_chat_message(
    payload: ChatRequest,
    chatbot: ChatbotService = Depends(get_chatbot_dep),
) -> ChatReplyResponse:
    return chatbot.handle_message(payload)


@router.get(
    "/sessions",
    response_model=List[ChatSessionSummary],
    summary="List recent chatbot conversation sessions",
)
def list_chat_sessions(
    limit: int = Query(default=30, ge=1, le=100),
    chat_repo: ChatRepository = Depends(get_chat_repo_dep),
) -> List[ChatSessionSummary]:
    return chat_repo.list_sessions(limit=limit)


@router.get(
    "/sessions/{session_id}",
    response_model=ChatSessionDetail,
    summary="Get full message history for a chat session",
)
def get_chat_session(
    session_id: str,
    chat_repo: ChatRepository = Depends(get_chat_repo_dep),
) -> ChatSessionDetail:
    detail = chat_repo.get_session_detail(session_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found.",
        )
    return detail


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a chat session and its messages",
)
def delete_chat_session(
    session_id: str,
    chat_repo: ChatRepository = Depends(get_chat_repo_dep),
) -> None:
    deleted = chat_repo.delete_session(session_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found.",
        )
