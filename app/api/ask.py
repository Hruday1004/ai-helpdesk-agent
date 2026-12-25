"""AI Support Agent Q&A endpoint combining RAG retrieval, triage, and auto-ticketing."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_agent_dep, verify_api_key
from app.models.schemas import AskRequest, AskResponse
from app.services.support_agent import SupportAgentService

router = APIRouter(tags=["AI Support Agent"], dependencies=[Depends(verify_api_key)])


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Ask the AI Help Desk Agent (RAG + auto-triage + optional auto-ticket)",
)
def ask_agent(
    payload: AskRequest,
    agent: SupportAgentService = Depends(get_agent_dep),
) -> AskResponse:
    return agent.handle_question(payload)
