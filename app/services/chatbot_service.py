"""Multi-turn Customer Support & Guidance Chatbot powered by RAG + optional Anthropic Claude.

Handles:
- Friendly greetings & onboarding guidance
- Interactive help menu & topic quick replies
- Live ticket status lookup (e.g. "status of INC-20261225-XXXXXX")
- One-click ticket creation from chat conversation context
- Grounded IT & customer guidance using the Knowledge Base (and Claude when configured)
- Automatic escalation on urgent/security issues
"""

from __future__ import annotations

import re
from typing import List, Optional

from app.config import Settings
from app.models.schemas import (
    ChatQuickReply,
    ChatReplyResponse,
    ChatRequest,
    CommentAuthorType,
    RetrievedChunk,
    TicketResponse,
)
from app.repositories.chat_repo import ChatRepository
from app.repositories.ticket_repo import TicketRepository
from app.services.llm_provider import LLMProvider
from app.services.rag_engine import BaseRetriever
from app.services.triage_service import TriageService

TICKET_ID_PATTERN = re.compile(r"\b(INC-\d{8}-[A-Z0-9]{6})\b", re.IGNORECASE)

GREETING_PATTERN = re.compile(
    r"^\s*(hi|hello|hey|good morning|good afternoon|good evening|hola|namaste|yo|greetings)[\s!.,?]*$",
    re.IGNORECASE,
)

THANKS_PATTERN = re.compile(
    r"\b(thanks|thank you|thx|awesome|great|that helped|problem solved|resolved|got it|bye|goodbye)\b",
    re.IGNORECASE,
)

MENU_PATTERN = re.compile(
    r"^\s*(help|menu|guide|start|options|what can you do|how can you help|commands|topics)[\s!?.,]*$",
    re.IGNORECASE,
)

CREATE_TICKET_PATTERN = re.compile(
    r"\b(create\s+(a\s+)?ticket|open\s+(a\s+)?ticket|raise\s+(a\s+)?ticket|submit\s+(a\s+)?ticket|didn'?t\s+work|still\s+(not\s+working|broken)|talk\s+to\s+(a\s+)?(human|agent|support|engineer)|contact\s+support|escalate)\b",
    re.IGNORECASE,
)

TRACK_TICKET_PATTERN = re.compile(
    r"\b(track\s+(my\s+)?ticket|check\s+(my\s+)?ticket|ticket\s+status|my\s+tickets|recent\s+tickets|status\s+of)\b",
    re.IGNORECASE,
)

DEFAULT_QUICK_REPLIES = [
    ChatQuickReply(label="VPN not connecting", message="My VPN is not connecting"),
    ChatQuickReply(label="Password / MFA help", message="I am locked out of my password or MFA"),
    ChatQuickReply(label="Report phishing email", message="I received a suspicious phishing email"),
    ChatQuickReply(label="Software request", message="How do I install software or request a license?"),
    ChatQuickReply(label="Check ticket status", message="Check my tickets"),
    ChatQuickReply(label="Create a ticket", message="Create a support ticket"),
]

POST_ANSWER_REPLIES = [
    ChatQuickReply(label="Didn't work — Create ticket", message="That didn't work, please create a ticket"),
    ChatQuickReply(label="Check my tickets", message="Check my tickets"),
    ChatQuickReply(label="Show help menu", message="help"),
    ChatQuickReply(label="Thanks, problem solved!", message="Thanks, that helped!"),
]


class ChatbotService:
    """Conversational guidance chatbot layered on top of RAG, triage, and tickets."""

    def __init__(
        self,
        *,
        settings: Settings,
        chat_repo: ChatRepository,
        ticket_repo: TicketRepository,
        retriever: BaseRetriever,
        llm_provider: LLMProvider,
        triage_service: TriageService,
    ) -> None:
        self.settings = settings
        self.chat_repo = chat_repo
        self.ticket_repo = ticket_repo
        self.retriever = retriever
        self.llm_provider = llm_provider
        self.triage_service = triage_service

    def handle_message(self, request: ChatRequest) -> ChatReplyResponse:
        text = request.message.strip()
        session_id, last_issue = self.chat_repo.get_or_create_session(
            request.session_id,
            user_name=request.user_name,
            user_email=request.user_email,
        )

        # Save user message
        self.chat_repo.add_message(session_id, role="user", content=text)

        # Route intent cleanly
        ticket_id_match = TICKET_ID_PATTERN.search(text)
        if ticket_id_match:
            response_data = self._handle_ticket_lookup(ticket_id_match.group(1).upper())
        elif GREETING_PATTERN.match(text):
            response_data = self._handle_greeting(request.user_name)
        elif MENU_PATTERN.match(text):
            response_data = self._handle_help_menu()
        elif TRACK_TICKET_PATTERN.search(text) and len(text.split()) <= 6:
            response_data = self._handle_recent_tickets()
        elif CREATE_TICKET_PATTERN.search(text):
            response_data = self._handle_ticket_creation(
                session_id=session_id,
                user_name=request.user_name,
                user_email=request.user_email,
                message=text,
                last_issue=last_issue,
            )
        elif THANKS_PATTERN.search(text) and len(text.split()) <= 8:
            response_data = self._handle_thanks()
        else:
            response_data = self._handle_knowledge_query(
                session_id=session_id,
                user_name=request.user_name,
                user_email=request.user_email,
                question=text,
            )

        (
            reply_text,
            intent,
            answer_mode,
            confidence,
            sources,
            quick_replies,
            ticket_created,
            ticket,
        ) = response_data

        saved_msg = self.chat_repo.add_message(
            session_id,
            role="assistant",
            content=reply_text,
            quick_replies=quick_replies,
            sources=sources,
            ticket_id=ticket.id if ticket else None,
            intent=intent,
        )

        return ChatReplyResponse(
            session_id=session_id,
            reply=reply_text,
            intent=intent,
            answer_mode=answer_mode,
            rag_confidence=confidence,
            sources=sources,
            quick_replies=quick_replies,
            ticket_created=ticket_created,
            ticket=ticket,
            created_at=saved_msg.created_at,
        )

    def _handle_greeting(self, user_name: str) -> tuple:
        first_name = user_name.split()[0] if user_name and user_name != "Guest User" else "there"
        reply = (
            f"Hi {first_name}! I'm your **AI Help Desk Assistant**.\n\n"
            "I can help you troubleshoot IT issues step by step, answer questions from our Knowledge Base, "
            "check ticket statuses, or create and escalate a support ticket for you.\n\n"
            "Choose a topic below or simply type your question!"
        )
        return (reply, "greeting", "guided", None, [], DEFAULT_QUICK_REPLIES, False, None)

    def _handle_help_menu(self) -> tuple:
        reply = (
            "Here is what I can help you with:\n\n"
            "1. **Troubleshooting & Guides** — VPN, Wi-Fi, passwords, MFA, email, Outlook/Zoom, printers, laptops, and cloud/GitHub access.\n"
            "2. **Security Incidents** — Phishing emails, suspicious links, or malware (escalated immediately to SecOps).\n"
            "3. **Software & Hardware Requests** — Installing apps, licenses, monitors, and new-hire onboarding.\n"
            "4. **Ticket Tracking** — Paste a ticket ID like `INC-20261225-ABC123` or say *\"Check my tickets\"*.\n"
            "5. **Human Support** — Say *\"Create a ticket\"* anytime and I will route it to the right team."
        )
        return (reply, "help_menu", "guided", None, [], DEFAULT_QUICK_REPLIES, False, None)

    def _handle_thanks(self) -> tuple:
        reply = (
            "You're very welcome! I'm glad I could help.\n\n"
            "If anything else comes up—or if you want to check a ticket or start a new request—just send a message anytime."
        )
        replies = [
            ChatQuickReply(label="Show help menu", message="help"),
            ChatQuickReply(label="Check my tickets", message="Check my tickets"),
        ]
        return (reply, "closing", "guided", None, [], replies, False, None)

    def _handle_ticket_lookup(self, ticket_id: str) -> tuple:
        ticket = self.ticket_repo.get_ticket(ticket_id)
        if not ticket:
            reply = (
                f"I couldn't find a ticket with ID **{ticket_id}**.\n\n"
                "Please double-check the ID format (`INC-YYYYMMDD-XXXXXX`), or tap **Check my tickets** to view recent tickets."
            )
            replies = [
                ChatQuickReply(label="Check my tickets", message="Check my tickets"),
                ChatQuickReply(label="Create a ticket", message="Create a support ticket"),
            ]
            return (reply, "ticket_lookup_not_found", "guided", None, [], replies, False, None)

        esc_note = f"\n- **Escalated:** Yes ({ticket.escalation_reason})" if ticket.is_escalated else ""
        sla_note = ticket.sla_due_at.strftime("%b %d, %H:%M UTC") if ticket.sla_due_at else "—"
        reply = (
            f"Here is the latest update on **{ticket.id}**:\n\n"
            f"- **Subject:** {ticket.title}\n"
            f"- **Status:** {ticket.status.value.replace('_', ' ').title()}\n"
            f"- **Priority:** {ticket.priority.value.upper()}\n"
            f"- **Assigned Team:** {ticket.assigned_team}\n"
            f"- **SLA Due:** {sla_note}{esc_note}"
        )
        replies = [
            ChatQuickReply(label="Ask another question", message="help"),
            ChatQuickReply(label="Create another ticket", message="Create a support ticket"),
        ]
        return (reply, "ticket_lookup", "guided", None, [], replies, False, ticket)

    def _handle_recent_tickets(self) -> tuple:
        items, total = self.ticket_repo.list_tickets(limit=5)
        if not items:
            reply = "There are no support tickets in the queue yet. If you have an issue, just describe it and I can help or open a ticket for you!"
            return (reply, "recent_tickets", "guided", None, [], DEFAULT_QUICK_REPLIES, False, None)

        lines = [f"Here are the most recent tickets (**{total}** total):\n"]
        quick_replies: List[ChatQuickReply] = []
        for t in items:
            badge = "ESCALATED" if t.is_escalated else t.status.value.replace("_", " ").upper()
            lines.append(f"- **{t.id}** ({t.priority.value.upper()} · {badge}) — {t.title}")
            if len(quick_replies) < 3:
                quick_replies.append(ChatQuickReply(label=f"Track {t.id}", message=f"Status of {t.id}"))

        quick_replies.append(ChatQuickReply(label="Show help menu", message="help"))
        return ("\n".join(lines), "recent_tickets", "guided", None, [], quick_replies, False, None)

    def _handle_ticket_creation(
        self,
        *,
        session_id: str,
        user_name: str,
        user_email: Optional[str],
        message: str,
        last_issue: Optional[str],
    ) -> tuple:
        generic_trigger = len(message.split()) <= 7 and not any(
            kw in message.lower()
            for kw in ("vpn", "mfa", "password", "phishing", "laptop", "wifi", "printer", "outlook", "api", "outage")
        )
        if generic_trigger and not last_issue:
            reply = (
                "I'd be happy to open a support ticket for you! "
                "Please briefly describe the problem (for example: *\"My Outlook won't sync emails\"* or *\"My laptop battery drains in 1 hour\"*), "
                "and I will automatically categorize, prioritize, and route it to the right IT team."
            )
            replies = [
                ChatQuickReply(label="VPN issue", message="My VPN is failing to connect with error 412"),
                ChatQuickReply(label="MFA lockout", message="I lost my phone and am locked out of Okta MFA"),
                ChatQuickReply(label="Laptop problem", message="My laptop is very slow and freezing"),
            ]
            return (reply, "ticket_prompt", "guided", None, [], replies, False, None)

        issue_text = last_issue if (generic_trigger and last_issue) else message
        triage = self.triage_service.evaluate(issue_text)
        title = " ".join(issue_text.split())
        if len(title) > 85:
            title = title[:82].rstrip() + "..."

        ticket = self.ticket_repo.create_ticket(
            title=title,
            description=issue_text,
            requester_name=user_name,
            requester_email=user_email,
            category=triage.category,
            priority=triage.priority,
            assigned_team=triage.assigned_team,
            sla_hours=triage.sla_hours,
            is_escalated=triage.should_escalate,
            escalation_reason=triage.escalation_reason,
            triage_reasons=triage.reasons,
            rag_confidence=None,
            source="chatbot",
            actor="Help Desk Chatbot",
            initial_comment=(
                "Help Desk Chatbot",
                CommentAuthorType.AI,
                f"Created from live chat session `{session_id}`.\n\nTriage notes:\n- " + "\n- ".join(triage.reasons),
            ),
        )

        esc_line = (
            f"\n- **Escalated:** Yes — {triage.escalation_reason}"
            if ticket.is_escalated
            else ""
        )
        reply = (
            f"I've created ticket **{ticket.id}** for you!\n\n"
            f"- **Category:** {ticket.category.value.replace('_', ' ').title()}\n"
            f"- **Priority:** {ticket.priority.value.upper()} (SLA: {triage.sla_hours}h)\n"
            f"- **Assigned Team:** {ticket.assigned_team}{esc_line}\n\n"
            f"You can check its status anytime by sending **{ticket.id}** right here."
        )
        replies = [
            ChatQuickReply(label=f"Track {ticket.id}", message=f"Status of {ticket.id}"),
            ChatQuickReply(label="Ask another question", message="help"),
        ]
        return (reply, "ticket_created", "guided", None, [], replies, True, ticket)

    def _handle_knowledge_query(
        self,
        *,
        session_id: str,
        user_name: str,
        user_email: Optional[str],
        question: str,
    ) -> tuple:
        self.chat_repo.set_last_issue(session_id, question)
        sources: List[RetrievedChunk] = self.retriever.retrieve(
            query=question,
            top_k=self.settings.rag_top_k,
            min_score=self.settings.rag_min_score,
        )
        rag_confidence = round(sources[0].score, 4) if sources else 0.0
        confident = rag_confidence >= self.settings.rag_confidence_threshold

        triage = self.triage_service.evaluate(
            question,
            rag_confidence=rag_confidence,
            rag_threshold=self.settings.rag_confidence_threshold,
        )

        generated = self.llm_provider.generate(
            question=question,
            chunks=sources,
            confident=confident,
        )

        ticket: Optional[TicketResponse] = None
        ticket_created = False
        reply_text = generated.text

        # Auto-create & escalate critical / security / MFA lockout issues right from chat
        if triage.should_escalate and self.settings.auto_create_on_escalation:
            title = " ".join(question.split())
            if len(title) > 85:
                title = title[:82].rstrip() + "..."
            ticket = self.ticket_repo.create_ticket(
                title=title,
                description=question,
                requester_name=user_name,
                requester_email=user_email,
                category=triage.category,
                priority=triage.priority,
                assigned_team=triage.assigned_team,
                sla_hours=triage.sla_hours,
                is_escalated=True,
                escalation_reason=triage.escalation_reason,
                triage_reasons=triage.reasons,
                rag_confidence=rag_confidence,
                source="chatbot",
                actor="Help Desk Chatbot",
                initial_comment=(
                    "Help Desk Chatbot",
                    CommentAuthorType.AI,
                    f"Auto-escalated from chat session `{session_id}`.\n\n{generated.text}",
                ),
            )
            ticket_created = True
            reply_text += (
                f"\n\n**Urgent Ticket Auto-Created:** **{ticket.id}** "
                f"({ticket.priority.value.upper()}, routed to **{ticket.assigned_team}** · SLA: {triage.sla_hours}h)."
            )
            quick_replies = [
                ChatQuickReply(label=f"Track {ticket.id}", message=f"Status of {ticket.id}"),
                ChatQuickReply(label="Show help menu", message="help"),
            ]
        elif not confident:
            reply_text += (
                "\n\nI'm not fully certain this matches your exact question. "
                "Would you like me to create a support ticket so an IT engineer can guide you personally?"
            )
            quick_replies = [
                ChatQuickReply(label="Yes, create a ticket", message="Create a ticket for my issue"),
                ChatQuickReply(label="Show help menu", message="help"),
            ]
        else:
            quick_replies = POST_ANSWER_REPLIES

        return (
            reply_text,
            "kb_answer",
            generated.mode,
            rag_confidence,
            sources,
            quick_replies,
            ticket_created,
            ticket,
        )
