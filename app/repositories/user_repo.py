"""User repository handling account storage in SQLite (with hashed passwords only)."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from typing import Optional, Tuple

from app.database import Database, utc_now_iso
from app.models.schemas import UserPublicResponse


def _row_to_public_user(row: sqlite3.Row) -> UserPublicResponse:
    return UserPublicResponse(
        id=row["id"],
        full_name=row["full_name"],
        username=row["username"],
        email=row["email"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        last_login_at=datetime.fromisoformat(row["last_login_at"]) if row["last_login_at"] else None,
    )


class UserRepository:
    """Data access layer for registered users."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_user(
        self,
        *,
        full_name: str,
        username: str,
        email: str,
        password_hash: str,
        role: str = "user",
    ) -> UserPublicResponse:
        user_id = f"USR-{uuid.uuid4().hex[:10].upper()}"
        now = utc_now_iso()
        clean_username = username.strip().lower()
        clean_email = email.strip().lower()

        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT username, email FROM users WHERE username = ? OR email = ?",
                (clean_username, clean_email),
            ).fetchone()
            if existing:
                if existing["username"].lower() == clean_username:
                    raise ValueError("That username is already taken.")
                raise ValueError("An account with that email already exists.")

            conn.execute(
                """
                INSERT INTO users
                    (id, full_name, username, email, password_hash, role, is_active, created_at, last_login_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (user_id, full_name.strip(), clean_username, clean_email, password_hash, role, now, now),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_public_user(row)

    def get_auth_record(self, identifier: str) -> Optional[Tuple[UserPublicResponse, str]]:
        """Look up user by username OR email, returning (public_user, password_hash)."""
        cleaned = identifier.strip().lower()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ? OR email = ?",
                (cleaned, cleaned),
            ).fetchone()
        if not row:
            return None
        return _row_to_public_user(row), str(row["password_hash"])

    def get_by_id(self, user_id: str) -> Optional[UserPublicResponse]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_public_user(row) if row else None

    def update_last_login(self, user_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE id = ?",
                (utc_now_iso(), user_id),
            )

    def count_users(self) -> int:
        with self.db.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
