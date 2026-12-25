"""REST API endpoints for IT support tickets, comments, escalations, and analytics."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    get_kb_repo_dep,
    get_retriever_dep,
    get_settings_dep,
    get_ticket_repo_dep,
    get_triage_dep,
    verify_api_key,
)
from app.config import Settings
from app.models.schemas import (
    TicketCategory,
    TicketCommentCreate,
    TicketCommentResponse,
    TicketCreate,
    TicketDetailResponse,
    TicketEscalateRequest,
    TicketListResponse,
    TicketPriority,
    TicketResponse,
    TicketStatsResponse,
    TicketStatus,
    TicketUpdate,
)
from app.repositories.kb_repo import KBRepository
from app.repositories.ticket_repo import TicketRepository
from app.services.rag_engine import BaseRetriever
from app.services.triage_service import TriageService

router = APIRouter(
    prefix="/tickets",
    tags=["Tickets"],
    dependencies=[Depends(verify_api_key)],
)


@router.get(
    "/stats/summary",
    response_model=TicketStatsResponse,
    summary="Get ticket analytics and SLA summary",
)
def get_ticket_stats(
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
    kb_repo: KBRepository = Depends(get_kb_repo_dep),
) -> TicketStatsResponse:
    return ticket_repo.get_stats(total_kb_articles=kb_repo.count_articles())


@router.get(
    "",
    response_model=TicketListResponse,
    summary="List and filter IT support tickets",
)
def list_tickets(
    ticket_status: Optional[TicketStatus] = Query(default=None, alias="status"),
    priority: Optional[TicketPriority] = Query(default=None),
    category: Optional[TicketCategory] = Query(default=None),
    is_escalated: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketListResponse:
    items, total = ticket_repo.list_tickets(
        status=ticket_status,
        priority=priority,
        category=category,
        is_escalated=is_escalated,
        search=search,
        limit=limit,
        offset=offset,
    )
    return TicketListResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a ticket with automatic rule-based triage and escalation",
)
def create_ticket(
    payload: TicketCreate,
    settings: Settings = Depends(get_settings_dep),
    retriever: BaseRetriever = Depends(get_retriever_dep),
    triage_service: TriageService = Depends(get_triage_dep),
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketResponse:
    combined_text = f"{payload.title}\n{payload.description}"
    hits = retriever.retrieve(
        query=combined_text,
        top_k=1,
        min_score=settings.rag_min_score,
    )
    rag_confidence = round(hits[0].score, 4) if hits else 0.0

    decision = triage_service.evaluate(
        combined_text,
        rag_confidence=rag_confidence,
        rag_threshold=settings.rag_confidence_threshold,
        explicit_category=payload.category,
        explicit_priority=payload.priority,
    )

    return ticket_repo.create_ticket(
        title=payload.title,
        description=payload.description,
        requester_name=payload.requester_name,
        requester_email=payload.requester_email,
        category=decision.category,
        priority=decision.priority,
        assigned_team=decision.assigned_team,
        sla_hours=decision.sla_hours,
        is_escalated=decision.should_escalate,
        escalation_reason=decision.escalation_reason,
        triage_reasons=decision.reasons,
        rag_confidence=rag_confidence,
        source=payload.source,
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketDetailResponse,
    summary="Retrieve ticket details, comments, and audit history",
)
def get_ticket(
    ticket_id: str,
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketDetailResponse:
    detail = ticket_repo.get_ticket_detail(ticket_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found.",
        )
    return detail


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
    summary="Update ticket status, priority, category, assignment, or resolution notes",
)
def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketResponse:
    updated = ticket_repo.update_ticket(ticket_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found.",
        )
    return updated


@router.post(
    "/{ticket_id}/escalate",
    response_model=TicketResponse,
    summary="Escalate an existing ticket to a specialist team",
)
def escalate_ticket(
    ticket_id: str,
    payload: TicketEscalateRequest,
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketResponse:
    escalated = ticket_repo.escalate_ticket(
        ticket_id,
        reason=payload.reason,
        target_team=payload.target_team,
        priority=payload.priority,
        actor=payload.actor,
    )
    if not escalated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found.",
        )
    return escalated


@router.post(
    "/{ticket_id}/comments",
    response_model=TicketCommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment to a ticket",
)
def add_comment(
    ticket_id: str,
    payload: TicketCommentCreate,
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> TicketCommentResponse:
    comment = ticket_repo.add_comment(ticket_id, payload)
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found.",
        )
    return comment


@router.delete(
    "/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a ticket permanently",
)
def delete_ticket(
    ticket_id: str,
    ticket_repo: TicketRepository = Depends(get_ticket_repo_dep),
) -> None:
    deleted = ticket_repo.delete_ticket(ticket_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found.",
        )
