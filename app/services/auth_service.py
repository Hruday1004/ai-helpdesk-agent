"""Password hashing (salted scrypt) and JWT authentication service."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

from app.config import Settings
from app.models.schemas import (
    AuthTokenResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserSignupRequest,
)
from app.repositories.user_repo import UserRepository

# Memory-hard scrypt parameters (stdlib, no external C dependencies needed)
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Hash a password using salted scrypt; returns format 'scrypt$salt_b64$hash_b64'."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(digest).decode("ascii")
    return f"scrypt${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salted scrypt hash."""
    try:
        scheme, salt_b64, hash_b64 = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(hash_b64.encode("ascii"))
        computed = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
        )
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


class AuthService:
    """Handles user registration, sign-in verification, and JWT token lifecycle."""

    def __init__(self, *, settings: Settings, user_repo: UserRepository) -> None:
        self.settings = settings
        self.user_repo = user_repo

    def create_access_token(self, user: UserPublicResponse) -> str:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(minutes=self.settings.jwt_expire_minutes)
        payload = {
            "sub": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "iat": int(now.timestamp()),
            "exp": int(expires.timestamp()),
        }
        return jwt.encode(payload, self.settings.jwt_secret_key, algorithm="HS256")

    def decode_access_token(self, token: str) -> Optional[UserPublicResponse]:
        try:
            payload = jwt.decode(
                token,
                self.settings.jwt_secret_key,
                algorithms=["HS256"],
            )
            user_id = payload.get("sub")
            if not user_id:
                return None
            user = self.user_repo.get_by_id(str(user_id))
            if not user or not user.is_active:
                return None
            return user
        except jwt.PyJWTError:
            return None

    def signup(self, payload: UserSignupRequest) -> AuthTokenResponse:
        if "@" not in payload.email or "." not in payload.email.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")

        pw_hash = hash_password(payload.password)
        user = self.user_repo.create_user(
            full_name=payload.full_name,
            username=payload.username,
            email=payload.email,
            password_hash=pw_hash,
            role="user",
        )
        token = self.create_access_token(user)
        return AuthTokenResponse(
            access_token=token,
            expires_in_minutes=self.settings.jwt_expire_minutes,
            user=user,
        )

    def login(self, payload: UserLoginRequest) -> Optional[AuthTokenResponse]:
        record = self.user_repo.get_auth_record(payload.identifier)
        if not record:
            return None
        user, stored_hash = record
        if not user.is_active or not verify_password(payload.password, stored_hash):
            return None

        self.user_repo.update_last_login(user.id)
        refreshed = self.user_repo.get_by_id(user.id) or user
        token = self.create_access_token(refreshed)
        return AuthTokenResponse(
            access_token=token,
            expires_in_minutes=self.settings.jwt_expire_minutes,
            user=refreshed,
        )
