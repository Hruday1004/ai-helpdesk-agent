"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient per test."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Create a fresh app instance backed by a temporary SQLite database."""
    db_file = tmp_path / "test_helpdesk.db"
    test_settings = Settings(
        app_env="testing",
        database_path=str(db_file),
        seed_kb_on_startup=True,
        anthropic_api_key="",  # Always deterministic offline mode in tests
        api_key="",
        log_level="WARNING",
    )
    app = create_app(custom_settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def protected_client(tmp_path: Path) -> Iterator[TestClient]:
    """Create an app instance with API key protection enabled."""
    db_file = tmp_path / "test_protected.db"
    test_settings = Settings(
        app_env="testing",
        database_path=str(db_file),
        seed_kb_on_startup=True,
        anthropic_api_key="",
        api_key="super-secret-test-key",
        log_level="WARNING",
    )
    app = create_app(custom_settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
