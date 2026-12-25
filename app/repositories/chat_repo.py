"""Repository layer for persistent multi-turn chatbot sessions and messages."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from typing import List, Optional

from app.database import Database, utc_now_iso
from app.models.schemas import (
    ChatMessageResponse,
    ChatQuickReply,
    ChatSessionDetail,
    ChatSessionSummary,
    RetrievedChunk,
)


def _row_to_message(row: sqlite3.Row) -> ChatMessageResponse:
    try:
        meta = json.loads(row["metadata"] or "{}")
    except json.JSONDecodeError:
        meta = {}

    quick_replies = [
        ChatQuickReply(**qr)
        for qr in meta.get("quick_replies", [])
        if isinstance(qr, dict) and "label" in qr and "message" in qr
    ]
    sources = [
        RetrievedChunk(**s)
        for s in meta.get("sources", [])
        if isinstance(s, dict) and "article_id" in s
    ]

    return ChatMessageResponse(
        id=int(row["id"]),
        session_id=row["session_id"],
        role=row["role"],
        content=row["content"],
        quick_replies=quick_replies,
        sources=sources,
        ticket_id=meta.get("ticket_id"),
        intent=meta.get("intent"),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class ChatRepository:
    """SQLite persistence for customer support chat sessions."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_or_create_session(
        self,
        session_id: Optional[str],
        *,
        user_name: str = "Guest User",
        user_email: Optional[str] = None,
    ) -> tuple[str, Optional[str]]:
        """Return (session_id, last_issue), creating a new session if missing."""
        now = utc_now_iso()
        with self.db.connect() as conn:
            if session_id:
                row = conn.execute(
                    "SELECT id, last_issue FROM chat_sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()
                if row:
                    return str(row["id"]), row["last_issue"]

            new_id = session_id.strip() if session_id and session_id.strip() else f"chat-{uuid.uuid4().hex[:10]}"
            conn.execute(
                """
                INSERT INTO chat_sessions (id, user_name, user_email, last_issue, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (new_id, user_name.strip(), user_email, None, now, now),
            )
            return new_id, None

    def set_last_issue(self, session_id: str, issue_text: str) -> None:
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE chat_sessions SET last_issue = ?, updated_at = ? WHERE id = ?",
                (issue_text.strip(), now, session_id),
            )

    def add_message(
        self,
        session_id: str,
        *,
        role: str,
        content: str,
        quick_replies: Optional[List[ChatQuickReply]] = None,
        sources: Optional[List[RetrievedChunk]] = None,
        ticket_id: Optional[str] = None,
        intent: Optional[str] = None,
    ) -> ChatMessageResponse:
        now = utc_now_iso()
        metadata = {
            "quick_replies": [qr.model_dump() for qr in (quick_replies or [])],
            "sources": [s.model_dump() for s in (sources or [])],
            "ticket_id": ticket_id,
            "intent": intent,
        }
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, metadata, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, role, content, json.dumps(metadata), now),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
            row = conn.execute(
                "SELECT * FROM chat_messages WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return _row_to_message(row)

    def list_sessions(self, limit: int = 30) -> List[ChatSessionSummary]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.user_name, s.user_email, s.created_at, s.updated_at,
                       COUNT(m.id) AS message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            ChatSessionSummary(
                id=r["id"],
                user_name=r["user_name"],
                user_email=r["user_email"],
                message_count=int(r["message_count"]),
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
            )
            for r in rows
        ]

    def get_session_detail(self, session_id: str) -> Optional[ChatSessionDetail]:
        with self.db.connect() as conn:
            session_row = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if not session_row:
                return None

            msg_rows = conn.execute(
                "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()

        return ChatSessionDetail(
            id=session_row["id"],
            user_name=session_row["user_name"],
            user_email=session_row["user_email"],
            messages=[_row_to_message(r) for r in msg_rows],
            created_at=datetime.fromisoformat(session_row["created_at"]),
            updated_at=datetime.fromisoformat(session_row["updated_at"]),
        )

    def delete_session(self, session_id: str) -> bool:
        with self.db.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM chat_sessions WHERE id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0
