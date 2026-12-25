"""Authentication REST API endpoints: Sign Up, Sign In, Current User, and Logout."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.deps import get_auth_service_dep
from app.models.schemas import (
    AuthTokenResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserSignupRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    auth_service: AuthService = Depends(get_auth_service_dep),
) -> UserPublicResponse:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token.",
        )
    token = authorization.split(" ", 1)[1].strip()
    user = auth_service.decode_access_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please sign in again.",
        )
    return user


@router.post(
    "/signup",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account (password stored as salted scrypt hash in SQLite)",
)
def signup(
    payload: UserSignupRequest,
    auth_service: AuthService = Depends(get_auth_service_dep),
) -> AuthTokenResponse:
    try:
        return auth_service.signup(payload)
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_409_CONFLICT if "already" in msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg) from exc


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Sign in with username or email and password",
)
def login(
    payload: UserLoginRequest,
    auth_service: AuthService = Depends(get_auth_service_dep),
) -> AuthTokenResponse:
    token_res = auth_service.login(payload)
    if not token_res:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )
    return token_res


@router.get(
    "/me",
    response_model=UserPublicResponse,
    summary="Get the currently authenticated user profile",
)
def read_me(current_user: UserPublicResponse = Depends(get_current_user)) -> UserPublicResponse:
    return current_user


@router.post("/logout", summary="Sign out (client clears the stored JWT token)")
def logout() -> dict:
    return {"status": "signed_out"}
