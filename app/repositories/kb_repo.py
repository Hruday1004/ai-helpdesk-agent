"""Knowledge Base repository for SQLite persistence."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from typing import List, Optional

from app.database import Database, utc_now_iso
from app.models.schemas import (
    KBArticleCreate,
    KBArticleResponse,
    KBArticleUpdate,
    TicketCategory,
)


def _row_to_article(row: sqlite3.Row) -> KBArticleResponse:
    tags_raw = row["tags"] or "[]"
    try:
        tags = json.loads(tags_raw)
    except json.JSONDecodeError:
        tags = []

    return KBArticleResponse(
        id=row["id"],
        title=row["title"],
        category=TicketCategory(row["category"]),
        tags=tags,
        content=row["content"],
        source_url=row["source_url"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


class KBRepository:
    """Data access layer for knowledge base articles."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _generate_next_id(self, conn: sqlite3.Connection) -> str:
        rows = conn.execute("SELECT id FROM kb_articles").fetchall()
        max_num = 0
        for row in rows:
            match = re.match(r"^KB-(\d+)$", row["id"])
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f"KB-{max_num + 1:03d}"

    def list_articles(
        self,
        category: Optional[TicketCategory] = None,
        search: Optional[str] = None,
    ) -> List[KBArticleResponse]:
        clauses: List[str] = []
        params: List[str] = []

        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)

        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(title LIKE ? OR content LIKE ? OR tags LIKE ?)")
            params.extend([like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM kb_articles {where} ORDER BY id ASC"

        with self.db.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_row_to_article(r) for r in rows]

    def get_article(self, article_id: str) -> Optional[KBArticleResponse]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM kb_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
        return _row_to_article(row) if row else None

    def create_article(self, payload: KBArticleCreate) -> KBArticleResponse:
        now = utc_now_iso()
        with self.db.connect() as conn:
            article_id = payload.id.strip().upper() if payload.id else self._generate_next_id(conn)
            existing = conn.execute(
                "SELECT 1 FROM kb_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
            if existing:
                raise ValueError(f"KB article with id '{article_id}' already exists.")

            conn.execute(
                """
                INSERT INTO kb_articles
                    (id, title, category, tags, content, source_url, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article_id,
                    payload.title.strip(),
                    payload.category.value,
                    json.dumps([t.strip().lower() for t in payload.tags if t.strip()]),
                    payload.content.strip(),
                    payload.source_url,
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM kb_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
        return _row_to_article(row)

    def update_article(
        self,
        article_id: str,
        payload: KBArticleUpdate,
    ) -> Optional[KBArticleResponse]:
        with self.db.connect() as conn:
            current = conn.execute(
                "SELECT * FROM kb_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
            if not current:
                return None

            title = payload.title.strip() if payload.title is not None else current["title"]
            category = payload.category.value if payload.category is not None else current["category"]
            tags = (
                json.dumps([t.strip().lower() for t in payload.tags if t.strip()])
                if payload.tags is not None
                else current["tags"]
            )
            content = payload.content.strip() if payload.content is not None else current["content"]
            source_url = (
                payload.source_url if payload.source_url is not None else current["source_url"]
            )
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE kb_articles
                SET title = ?, category = ?, tags = ?, content = ?, source_url = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, category, tags, content, source_url, now, article_id),
            )
            updated = conn.execute(
                "SELECT * FROM kb_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
        return _row_to_article(updated)

    def delete_article(self, article_id: str) -> bool:
        with self.db.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM kb_articles WHERE id = ?",
                (article_id,),
            )
            return cursor.rowcount > 0

    def count_articles(self) -> int:
        with self.db.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM kb_articles").fetchone()[0])
