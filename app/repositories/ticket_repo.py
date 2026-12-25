"""Ticket repository handling CRUD, comments, audit trail events, and analytics."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from app.database import Database, utc_now_iso
from app.models.schemas import (
    CommentAuthorType,
    TicketCategory,
    TicketCommentCreate,
    TicketCommentResponse,
    TicketDetailResponse,
    TicketEventResponse,
    TicketPriority,
    TicketResponse,
    TicketStatsResponse,
    TicketStatus,
    TicketUpdate,
)


def _row_to_ticket(row: sqlite3.Row) -> TicketResponse:
    try:
        reasons = json.loads(row["triage_reasons"] or "[]")
    except json.JSONDecodeError:
        reasons = []

    return TicketResponse(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        requester_name=row["requester_name"],
        requester_email=row["requester_email"],
        category=TicketCategory(row["category"]),
        priority=TicketPriority(row["priority"]),
        status=TicketStatus(row["status"]),
        assigned_team=row["assigned_team"],
        assigned_to=row["assigned_to"],
        is_escalated=bool(row["is_escalated"]),
        escalation_reason=row["escalation_reason"],
        triage_reasons=reasons,
        rag_confidence=row["rag_confidence"],
        source=row["source"],
        resolution_notes=row["resolution_notes"],
        sla_due_at=datetime.fromisoformat(row["sla_due_at"]) if row["sla_due_at"] else None,
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _row_to_comment(row: sqlite3.Row) -> TicketCommentResponse:
    return TicketCommentResponse(
        id=int(row["id"]),
        ticket_id=row["ticket_id"],
        author=row["author"],
        author_type=CommentAuthorType(row["author_type"]),
        body=row["body"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _row_to_event(row: sqlite3.Row) -> TicketEventResponse:
    return TicketEventResponse(
        id=int(row["id"]),
        ticket_id=row["ticket_id"],
        event_type=row["event_type"],
        actor=row["actor"],
        details=row["details"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class TicketRepository:
    """Data access layer for IT support tickets."""

    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def _generate_ticket_id() -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = uuid.uuid4().hex[:6].upper()
        return f"INC-{stamp}-{suffix}"

    def _add_event(
        self,
        conn: sqlite3.Connection,
        ticket_id: str,
        event_type: str,
        actor: str,
        details: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO ticket_events (ticket_id, event_type, actor, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ticket_id, event_type, actor, details, utc_now_iso()),
        )

    def create_ticket(
        self,
        *,
        title: str,
        description: str,
        requester_name: str,
        requester_email: Optional[str],
        category: TicketCategory,
        priority: TicketPriority,
        assigned_team: str,
        sla_hours: int,
        is_escalated: bool = False,
        escalation_reason: Optional[str] = None,
        triage_reasons: Optional[List[str]] = None,
        rag_confidence: Optional[float] = None,
        source: str = "api",
        actor: str = "AI Triage Engine",
        initial_comment: Optional[Tuple[str, CommentAuthorType, str]] = None,
    ) -> TicketResponse:
        ticket_id = self._generate_ticket_id()
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        sla_due = (now_dt + timedelta(hours=sla_hours)).isoformat()
        status = TicketStatus.ESCALATED if is_escalated else TicketStatus.OPEN

        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO tickets (
                    id, title, description, requester_name, requester_email,
                    category, priority, status, assigned_team, assigned_to,
                    is_escalated, escalation_reason, triage_reasons, rag_confidence,
                    source, resolution_notes, sla_due_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    title.strip(),
                    description.strip(),
                    requester_name.strip(),
                    requester_email,
                    category.value,
                    priority.value,
                    status.value,
                    assigned_team,
                    None,
                    1 if is_escalated else 0,
                    escalation_reason,
                    json.dumps(triage_reasons or []),
                    rag_confidence,
                    source,
                    None,
                    sla_due,
                    now,
                    now,
                ),
            )

            self._add_event(
                conn,
                ticket_id,
                "created",
                actor,
                f"Ticket created via '{source}' as {priority.value.upper()} / {category.value} -> {assigned_team}.",
            )
            if is_escalated:
                self._add_event(
                    conn,
                    ticket_id,
                    "auto_escalated",
                    actor,
                    escalation_reason or "Escalated automatically by triage policy.",
                )

            if initial_comment:
                c_author, c_type, c_body = initial_comment
                conn.execute(
                    """
                    INSERT INTO ticket_comments (ticket_id, author, author_type, body, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (ticket_id, c_author, c_type.value, c_body, now),
                )

            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
        return _row_to_ticket(row)

    def list_tickets(
        self,
        *,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        category: Optional[TicketCategory] = None,
        is_escalated: Optional[bool] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[TicketResponse], int]:
        clauses: List[str] = []
        params: List[object] = []

        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        if priority is not None:
            clauses.append("priority = ?")
            params.append(priority.value)
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)
        if is_escalated is not None:
            clauses.append("is_escalated = ?")
            params.append(1 if is_escalated else 0)
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(id LIKE ? OR title LIKE ? OR description LIKE ? OR requester_name LIKE ?)"
            )
            params.extend([like, like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.connect() as conn:
            total = int(
                conn.execute(f"SELECT COUNT(*) FROM tickets {where}", params).fetchone()[0]
            )
            rows = conn.execute(
                f"""
                SELECT * FROM tickets {where}
                ORDER BY
                    CASE priority
                        WHEN 'critical' THEN 1
                        WHEN 'high' THEN 2
                        WHEN 'medium' THEN 3
                        ELSE 4
                    END ASC,
                    created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        return [_row_to_ticket(r) for r in rows], total

    def get_ticket(self, ticket_id: str) -> Optional[TicketResponse]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
        return _row_to_ticket(row) if row else None

    def get_ticket_detail(self, ticket_id: str) -> Optional[TicketDetailResponse]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if not row:
                return None

            comment_rows = conn.execute(
                "SELECT * FROM ticket_comments WHERE ticket_id = ? ORDER BY id ASC",
                (ticket_id,),
            ).fetchall()
            event_rows = conn.execute(
                "SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY id DESC",
                (ticket_id,),
            ).fetchall()

        base = _row_to_ticket(row)
        return TicketDetailResponse(
            **base.model_dump(),
            comments=[_row_to_comment(c) for c in comment_rows],
            events=[_row_to_event(e) for e in event_rows],
        )

    def update_ticket(
        self,
        ticket_id: str,
        payload: TicketUpdate,
    ) -> Optional[TicketResponse]:
        with self.db.connect() as conn:
            current = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if not current:
                return None

            changes: List[str] = []
            updates: Dict[str, object] = {}

            for field in ("title", "description", "assigned_team", "assigned_to", "resolution_notes"):
                value = getattr(payload, field)
                if value is not None and value != current[field]:
                    updates[field] = value
                    changes.append(f"{field} updated")

            if payload.status is not None and payload.status.value != current["status"]:
                updates["status"] = payload.status.value
                changes.append(f"status: {current['status']} -> {payload.status.value}")

            if payload.priority is not None and payload.priority.value != current["priority"]:
                updates["priority"] = payload.priority.value
                changes.append(f"priority: {current['priority']} -> {payload.priority.value}")

            if payload.category is not None and payload.category.value != current["category"]:
                updates["category"] = payload.category.value
                changes.append(f"category: {current['category']} -> {payload.category.value}")

            if updates:
                updates["updated_at"] = utc_now_iso()
                set_clause = ", ".join(f"{col} = ?" for col in updates)
                conn.execute(
                    f"UPDATE tickets SET {set_clause} WHERE id = ?",
                    [*updates.values(), ticket_id],
                )
                self._add_event(
                    conn,
                    ticket_id,
                    "updated",
                    payload.actor,
                    "; ".join(changes),
                )

            updated = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
        return _row_to_ticket(updated)

    def escalate_ticket(
        self,
        ticket_id: str,
        *,
        reason: str,
        target_team: Optional[str],
        priority: Optional[TicketPriority],
        actor: str,
    ) -> Optional[TicketResponse]:
        with self.db.connect() as conn:
            current = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if not current:
                return None

            new_team = target_team or current["assigned_team"]
            new_priority = (
                priority.value
                if priority is not None
                else (
                    TicketPriority.HIGH.value
                    if current["priority"] in (TicketPriority.LOW.value, TicketPriority.MEDIUM.value)
                    else current["priority"]
                )
            )
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE tickets
                SET status = ?, priority = ?, assigned_team = ?,
                    is_escalated = 1, escalation_reason = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    TicketStatus.ESCALATED.value,
                    new_priority,
                    new_team,
                    reason.strip(),
                    now,
                    ticket_id,
                ),
            )
            self._add_event(
                conn,
                ticket_id,
                "escalated",
                actor,
                f"Escalated to {new_team} (priority={new_priority}): {reason.strip()}",
            )
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
        return _row_to_ticket(row)

    def add_comment(
        self,
        ticket_id: str,
        payload: TicketCommentCreate,
    ) -> Optional[TicketCommentResponse]:
        now = utc_now_iso()
        with self.db.connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if not exists:
                return None

            cursor = conn.execute(
                """
                INSERT INTO ticket_comments (ticket_id, author, author_type, body, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    payload.author.strip(),
                    payload.author_type.value,
                    payload.body.strip(),
                    now,
                ),
            )
            conn.execute(
                "UPDATE tickets SET updated_at = ? WHERE id = ?",
                (now, ticket_id),
            )
            self._add_event(
                conn,
                ticket_id,
                "comment_added",
                payload.author.strip(),
                f"Added {payload.author_type.value} comment.",
            )
            row = conn.execute(
                "SELECT * FROM ticket_comments WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return _row_to_comment(row)

    def delete_ticket(self, ticket_id: str) -> bool:
        with self.db.connect() as conn:
            cursor = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
            return cursor.rowcount > 0

    def get_stats(self, total_kb_articles: int = 0) -> TicketStatsResponse:
        now_iso = utc_now_iso()
        with self.db.connect() as conn:
            total = int(conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0])
            open_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tickets WHERE status NOT IN ('resolved', 'closed')"
                ).fetchone()[0]
            )
            escalated = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tickets WHERE is_escalated = 1 AND status NOT IN ('resolved', 'closed')"
                ).fetchone()[0]
            )
            critical = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tickets WHERE priority = 'critical' AND status NOT IN ('resolved', 'closed')"
                ).fetchone()[0]
            )
            resolved = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tickets WHERE status IN ('resolved', 'closed')"
                ).fetchone()[0]
            )
            overdue = int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM tickets
                    WHERE status NOT IN ('resolved', 'closed')
                      AND sla_due_at IS NOT NULL
                      AND sla_due_at < ?
                    """,
                    (now_iso,),
                ).fetchone()[0]
            )

            status_rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM tickets GROUP BY status"
            ).fetchall()
            priority_rows = conn.execute(
                "SELECT priority, COUNT(*) AS cnt FROM tickets GROUP BY priority"
            ).fetchall()
            category_rows = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM tickets GROUP BY category"
            ).fetchall()

        return TicketStatsResponse(
            total_tickets=total,
            open_tickets=open_cnt,
            escalated_tickets=escalated,
            critical_tickets=critical,
            resolved_tickets=resolved,
            overdue_sla_tickets=overdue,
            by_status={r["status"]: int(r["cnt"]) for r in status_rows},
            by_priority={r["priority"]: int(r["cnt"]) for r in priority_rows},
            by_category={r["category"]: int(r["cnt"]) for r in category_rows},
            total_kb_articles=total_kb_articles,
        )
