"""Orchestrator combining RAG retrieval, triage rules, LLM generation, and auto-ticketing."""

from __future__ import annotations

from typing import List, Optional

from app.config import Settings
from app.models.schemas import (
    AskRequest,
    AskResponse,
    CommentAuthorType,
    TicketResponse,
    TriageDecision,
)
from app.repositories.ticket_repo import TicketRepository
from app.services.llm_provider import LLMProvider
from app.services.rag_engine import BaseRetriever
from app.services.triage_service import TriageService


def _build_title(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    if len(cleaned) <= 85:
        return cleaned
    return cleaned[:82].rstrip() + "..."


def _build_suggested_actions(
    triage: TriageDecision,
    confident: bool,
    ticket_created: bool,
) -> List[str]:
    actions: List[str] = []
    if triage.should_escalate:
        actions.append(f"Escalate immediately to {triage.assigned_team} (SLA: {triage.sla_hours}h).")
    elif not confident:
        actions.append("Share exact error code, screenshot, or affected app to narrow diagnosis.")

    if ticket_created:
        actions.append("Track progress and add updates directly in the generated ticket.")
    elif not triage.should_escalate:
        actions.append("If the steps above do not resolve the issue, click 'Create Ticket' to contact IT.")

    return actions


class SupportAgentService:
    """End-to-end AI Help Desk Agent coordinating retrieval, answer synthesis, and ticketing."""

    def __init__(
        self,
        *,
        settings: Settings,
        retriever: BaseRetriever,
        llm_provider: LLMProvider,
        triage_service: TriageService,
        ticket_repo: TicketRepository,
    ) -> None:
        self.settings = settings
        self.retriever = retriever
        self.llm_provider = llm_provider
        self.triage_service = triage_service
        self.ticket_repo = ticket_repo

    def handle_question(self, request: AskRequest) -> AskResponse:
        top_k = request.top_k or self.settings.rag_top_k
        sources = self.retriever.retrieve(
            query=request.question,
            top_k=top_k,
            min_score=self.settings.rag_min_score,
        )
        rag_confidence = round(sources[0].score, 4) if sources else 0.0
        is_confident = rag_confidence >= self.settings.rag_confidence_threshold

        triage = self.triage_service.evaluate(
            request.question,
            rag_confidence=rag_confidence,
            rag_threshold=self.settings.rag_confidence_threshold,
        )

        generated = self.llm_provider.generate(
            question=request.question,
            chunks=sources,
            confident=is_confident,
        )

        # Decide whether to auto-create a ticket
        ticket_created = False
        creation_reason: Optional[str] = None
        ticket: Optional[TicketResponse] = None

        if request.force_create_ticket:
            creation_reason = "Ticket explicitly requested by user."
        elif request.allow_auto_ticket:
            if triage.should_escalate and self.settings.auto_create_on_escalation:
                creation_reason = triage.escalation_reason or "Escalation policy requires a tracked ticket."
            elif not is_confident and self.settings.auto_create_on_low_confidence:
                creation_reason = (
                    f"Low knowledge base confidence ({rag_confidence:.2f} < "
                    f"{self.settings.rag_confidence_threshold:.2f}); routed for human support."
                )

        if creation_reason:
            source_ids = ", ".join(sorted({s.article_id for s in sources})) or "None"
            initial_note = (
                f"**AI Agent Initial Assessment** (`{generated.mode}`, confidence={rag_confidence:.2f})\n"
                f"**Cited KB Sources:** {source_ids}\n\n"
                f"{generated.text}"
            )
            ticket = self.ticket_repo.create_ticket(
                title=_build_title(request.question),
                description=request.question.strip(),
                requester_name=request.requester_name,
                requester_email=request.requester_email,
                category=triage.category,
                priority=triage.priority,
                assigned_team=triage.assigned_team,
                sla_hours=triage.sla_hours,
                is_escalated=triage.should_escalate,
                escalation_reason=triage.escalation_reason,
                triage_reasons=triage.reasons,
                rag_confidence=rag_confidence,
                source="ai_agent",
                actor="AI Help Desk Agent",
                initial_comment=("AI Help Desk Agent", CommentAuthorType.AI, initial_note),
            )
            ticket_created = True

        return AskResponse(
            question=request.question,
            answer=generated.text,
            answer_mode=generated.mode,
            model_used=generated.model_used,
            rag_confidence=rag_confidence,
            is_confident=is_confident,
            sources=sources,
            triage=triage,
            ticket_created=ticket_created,
            ticket_creation_reason=creation_reason,
            ticket=ticket,
            suggested_actions=_build_suggested_actions(triage, is_confident, ticket_created),
        )
