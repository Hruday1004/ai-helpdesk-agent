"""FastAPI application factory with clean lifespan wiring and static dashboard hosting."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import ask, auth, chat, health, knowledge_base, tickets
from app.config import Settings, get_settings
from app.database import Database
from app.repositories.chat_repo import ChatRepository
from app.repositories.kb_repo import KBRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.user_repo import UserRepository
from app.services.auth_service import AuthService
from app.services.chatbot_service import ChatbotService
from app.services.llm_provider import build_llm_provider
from app.services.rag_engine import TfidfRAGEngine
from app.services.support_agent import SupportAgentService
from app.services.triage_service import TriageService

BASE_DIR = Path(__file__).resolve().parent
SEED_KB_PATH = BASE_DIR / "data" / "seed_kb.json"
STATIC_DIR = BASE_DIR / "static"


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure a FastAPI application instance.

    Accepts optional `custom_settings` so automated tests can inject isolated
    temporary SQLite databases and deterministic configs cleanly.
    """
    settings = custom_settings or get_settings()
    _configure_logging(settings.log_level)
    logger = logging.getLogger("app.main")

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.app_env)
        db = Database(settings.resolved_db_path)
        kb_repo = KBRepository(db)
        ticket_repo = TicketRepository(db)
        chat_repo = ChatRepository(db)
        user_repo = UserRepository(db)

        if settings.seed_kb_on_startup:
            seeded = db.seed_kb_if_empty(SEED_KB_PATH)
            if seeded:
                logger.info("Seeded %d initial KB articles.", seeded)

        retriever = TfidfRAGEngine(
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )
        retriever.index_articles(kb_repo.list_articles())

        llm_provider = build_llm_provider(settings)
        triage_service = TriageService()
        agent_service = SupportAgentService(
            settings=settings,
            retriever=retriever,
            llm_provider=llm_provider,
            triage_service=triage_service,
            ticket_repo=ticket_repo,
        )
        chatbot_service = ChatbotService(
            settings=settings,
            chat_repo=chat_repo,
            ticket_repo=ticket_repo,
            retriever=retriever,
            llm_provider=llm_provider,
            triage_service=triage_service,
        )

        auth_service = AuthService(settings=settings, user_repo=user_repo)

        app_instance.state.settings = settings
        app_instance.state.db = db
        app_instance.state.kb_repo = kb_repo
        app_instance.state.ticket_repo = ticket_repo
        app_instance.state.chat_repo = chat_repo
        app_instance.state.user_repo = user_repo
        app_instance.state.retriever = retriever
        app_instance.state.llm_provider = llm_provider
        app_instance.state.triage_service = triage_service
        app_instance.state.agent_service = agent_service
        app_instance.state.chatbot_service = chatbot_service
        app_instance.state.auth_service = auth_service

        yield
        logger.info("Shutting down %s.", settings.app_name)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Enterprise-ready RAG-based IT Support & Ticket Triage Agent built with FastAPI, "
            "Scikit-learn TF-IDF retrieval, SQLite persistence, rule-based priority/escalation, "
            "and optional Anthropic Claude LLM synthesis."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal server error occurred."},
        )

    # Register versioned API routes
    api_prefix = "/api/v1"
    application.include_router(health.router, prefix=api_prefix)
    application.include_router(auth.router, prefix=api_prefix)
    application.include_router(ask.router, prefix=api_prefix)
    application.include_router(chat.router, prefix=api_prefix)
    application.include_router(tickets.router, prefix=api_prefix)
    application.include_router(knowledge_base.router, prefix=api_prefix)

    # Mount static web console
    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @application.get("/", include_in_schema=False)
        def serve_dashboard() -> FileResponse:
            return FileResponse(STATIC_DIR / "index.html")

        @application.get("/auth", include_in_schema=False)
        @application.get("/login", include_in_schema=False)
        @application.get("/signup", include_in_schema=False)
        def serve_auth_page() -> FileResponse:
            return FileResponse(STATIC_DIR / "auth.html")

    return application


app = create_app()
