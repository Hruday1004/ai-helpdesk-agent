"""Strict Pydantic v2 schemas for tickets, knowledge base, triage, and RAG responses."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    ESCALATED = "escalated"
    WAITING_USER = "waiting_user"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TicketCategory(str, Enum):
    SECURITY = "security"
    NETWORK = "network"
    ACCESS_IDENTITY = "access_identity"
    EMAIL_COLLAB = "email_collab"
    HARDWARE = "hardware"
    SOFTWARE = "software"
    CLOUD_DEVOPS = "cloud_devops"
    ONBOARDING = "onboarding"
    GENERAL = "general"


class CommentAuthorType(str, Enum):
    USER = "user"
    AGENT = "agent"
    AI = "ai"
    SYSTEM = "system"


# ---------------------------------------------------------------------------
# Knowledge Base Schemas
# ---------------------------------------------------------------------------

class KBArticleBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    category: TicketCategory = TicketCategory.GENERAL
    tags: List[str] = Field(default_factory=list)
    content: str = Field(..., min_length=20)
    source_url: Optional[str] = None


class KBArticleCreate(KBArticleBase):
    id: Optional[str] = Field(
        default=None,
        max_length=40,
        description="Optional custom slug/ID (e.g., KB-016). Auto-generated if omitted.",
    )


class KBArticleUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    category: Optional[TicketCategory] = None
    tags: Optional[List[str]] = None
    content: Optional[str] = Field(default=None, min_length=20)
    source_url: Optional[str] = None


class KBArticleResponse(KBArticleBase):
    id: str
    created_at: datetime
    updated_at: datetime


class RetrievedChunk(BaseModel):
    article_id: str
    title: str
    category: str
    tags: List[str] = Field(default_factory=list)
    chunk_text: str
    score: float = Field(..., ge=0.0, le=1.0)
    chunk_index: int = 0


class KBSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=20)
    category: Optional[TicketCategory] = None


class KBSearchResponse(BaseModel):
    query: str
    results: List[RetrievedChunk]
    total_indexed_chunks: int
    total_indexed_articles: int


# ---------------------------------------------------------------------------
# Triage Schemas
# ---------------------------------------------------------------------------

class TriageDecision(BaseModel):
    category: TicketCategory
    priority: TicketPriority
    sla_hours: int
    assigned_team: str
    should_escalate: bool
    escalation_reason: Optional[str] = None
    reasons: List[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Ticket Schemas
# ---------------------------------------------------------------------------

class TicketCommentCreate(BaseModel):
    author: str = Field(default="Support Engineer", min_length=1, max_length=120)
    author_type: CommentAuthorType = CommentAuthorType.AGENT
    body: str = Field(..., min_length=1, max_length=5000)


class TicketCommentResponse(BaseModel):
    id: int
    ticket_id: str
    author: str
    author_type: CommentAuthorType
    body: str
    created_at: datetime


class TicketEventResponse(BaseModel):
    id: int
    ticket_id: str
    event_type: str
    actor: str
    details: str
    created_at: datetime


class TicketCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=8000)
    requester_name: str = Field(default="Anonymous User", min_length=1, max_length=120)
    requester_email: Optional[str] = Field(default=None, max_length=160)
    category: Optional[TicketCategory] = None
    priority: Optional[TicketPriority] = None
    source: str = Field(default="api", max_length=40)


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, min_length=5, max_length=8000)
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category: Optional[TicketCategory] = None
    assigned_team: Optional[str] = Field(default=None, max_length=120)
    assigned_to: Optional[str] = Field(default=None, max_length=120)
    resolution_notes: Optional[str] = Field(default=None, max_length=4000)
    actor: str = Field(default="Support Engineer", max_length=120)


class TicketEscalateRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)
    target_team: Optional[str] = Field(default=None, max_length=120)
    priority: Optional[TicketPriority] = None
    actor: str = Field(default="Support Engineer", max_length=120)


class TicketResponse(BaseModel):
    id: str
    title: str
    description: str
    requester_name: str
    requester_email: Optional[str] = None
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    assigned_team: str
    assigned_to: Optional[str] = None
    is_escalated: bool
    escalation_reason: Optional[str] = None
    triage_reasons: List[str] = Field(default_factory=list)
    rag_confidence: Optional[float] = None
    source: str
    resolution_notes: Optional[str] = None
    sla_due_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class TicketDetailResponse(TicketResponse):
    comments: List[TicketCommentResponse] = Field(default_factory=list)
    events: List[TicketEventResponse] = Field(default_factory=list)


class TicketListResponse(BaseModel):
    items: List[TicketResponse]
    total: int
    limit: int
    offset: int


class TicketStatsResponse(BaseModel):
    total_tickets: int
    open_tickets: int
    escalated_tickets: int
    critical_tickets: int
    resolved_tickets: int
    overdue_sla_tickets: int
    by_status: Dict[str, int]
    by_priority: Dict[str, int]
    by_category: Dict[str, int]
    total_kb_articles: int


# ---------------------------------------------------------------------------
# AI Help Desk Agent Schemas
# ---------------------------------------------------------------------------

class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=4000)
    requester_name: str = Field(default="End User", min_length=1, max_length=120)
    requester_email: Optional[str] = Field(default=None, max_length=160)
    force_create_ticket: bool = False
    allow_auto_ticket: bool = True
    top_k: Optional[int] = Field(default=None, ge=1, le=10)


class AskResponse(BaseModel):
    question: str
    answer: str
    answer_mode: str = Field(
        ...,
        description="'anthropic_rag' when synthesized by Claude, or 'extractive_rag' offline fallback.",
    )
    model_used: Optional[str] = None
    rag_confidence: float
    is_confident: bool
    sources: List[RetrievedChunk]
    triage: TriageDecision
    ticket_created: bool
    ticket_creation_reason: Optional[str] = None
    ticket: Optional[TicketResponse] = None
    suggested_actions: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Conversational Chatbot Schemas
# ---------------------------------------------------------------------------

class ChatQuickReply(BaseModel):
    label: str
    message: str


class ChatMessageResponse(BaseModel):
    id: int
    session_id: str
    role: str  # "user" or "assistant"
    content: str
    quick_replies: List[ChatQuickReply] = Field(default_factory=list)
    sources: List[RetrievedChunk] = Field(default_factory=list)
    ticket_id: Optional[str] = None
    intent: Optional[str] = None
    created_at: datetime


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[str] = Field(default=None, max_length=80)
    user_name: str = Field(default="Guest User", min_length=1, max_length=120)
    user_email: Optional[str] = Field(default=None, max_length=160)


class ChatReplyResponse(BaseModel):
    session_id: str
    reply: str
    intent: str
    answer_mode: str = "guided"
    rag_confidence: Optional[float] = None
    sources: List[RetrievedChunk] = Field(default_factory=list)
    quick_replies: List[ChatQuickReply] = Field(default_factory=list)
    ticket_created: bool = False
    ticket: Optional[TicketResponse] = None
    created_at: datetime


class ChatSessionSummary(BaseModel):
    id: str
    user_name: str
    user_email: Optional[str] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChatSessionDetail(BaseModel):
    id: str
    user_name: str
    user_email: Optional[str] = None
    messages: List[ChatMessageResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# User Authentication Schemas
# ---------------------------------------------------------------------------

class UserSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    identifier: str = Field(
        ...,
        min_length=3,
        max_length=160,
        description="Username or email address.",
    )
    password: str = Field(..., min_length=1, max_length=128)


class UserPublicResponse(BaseModel):
    id: str
    full_name: str
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserPublicResponse


