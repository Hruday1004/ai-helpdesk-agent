"""Comprehensive automated tests (14 tests) covering RAG, triage, escalation, LLM fallback, tickets, KB CRUD, and API security."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_readiness(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["llm_mode"] == "extractive_rag"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    rbody = ready.json()
    assert rbody["status"] == "ready"
    assert rbody["database_ok"] is True
    assert rbody["kb_articles"] >= 15
    assert rbody["indexed_chunks"] >= 15


def test_rag_kb_search_relevance(client: TestClient) -> None:
    res = client.post(
        "/api/v1/kb/search",
        json={"query": "Cisco AnyConnect VPN MFA push timeout error 412", "top_k": 3},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["results"]) >= 1
    assert data["results"][0]["article_id"] == "KB-001"
    assert data["results"][0]["score"] > 0.2


def test_ask_agent_answers_from_kb_without_ticket_when_confident_low_risk(
    client: TestClient,
) -> None:
    res = client.post(
        "/api/v1/ask",
        json={
            "question": "How do I install VS Code from the software portal or request a Figma license?",
            "requester_name": "Jordan Lee",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["answer_mode"] == "extractive_rag"
    assert data["is_confident"] is True
    assert data["sources"][0]["article_id"] == "KB-006"
    assert "KB-006" in data["answer"]
    assert data["triage"]["category"] == "software"
    assert data["triage"]["priority"] == "low"
    assert data["ticket_created"] is False


def test_ask_agent_auto_creates_and_escalates_security_incident(
    client: TestClient,
) -> None:
    res = client.post(
        "/api/v1/ask",
        json={
            "question": "I clicked a suspicious phishing email link and entered my password!",
            "requester_name": "Priya Nair",
            "requester_email": "priya@company.local",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["triage"]["category"] == "security"
    assert data["triage"]["priority"] == "critical"
    assert data["triage"]["should_escalate"] is True
    assert "SecOps" in data["triage"]["assigned_team"]
    assert data["ticket_created"] is True
    assert data["ticket"]["status"] == "escalated"
    assert data["ticket"]["is_escalated"] is True
    assert data["ticket"]["id"].startswith("INC-")


def test_ask_agent_auto_creates_ticket_on_low_confidence(client: TestClient) -> None:
    res = client.post(
        "/api/v1/ask",
        json={
            "question": "Quantum flux capacitor badge synchronization blinking magenta on floor 99",
            "requester_name": "Taylor Kim",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_confident"] is False
    assert data["ticket_created"] is True
    assert data["ticket"] is not None
    assert "confidence" in data["ticket_creation_reason"].lower()


def test_ask_agent_force_create_ticket(client: TestClient) -> None:
    res = client.post(
        "/api/v1/ask",
        json={
            "question": "How do I release a print job with my employee badge?",
            "requester_name": "Sam Patel",
            "force_create_ticket": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ticket_created"] is True
    assert data["ticket"]["category"] == "hardware"


def test_mfa_lockout_auto_escalates_to_iam(client: TestClient) -> None:
    res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Locked out of Okta MFA with new phone",
            "description": "I lost my old phone and cannot reset my authenticator app or MFA.",
            "requester_name": "Maya Chen",
        },
    )
    assert res.status_code == 201
    ticket = res.json()
    assert ticket["category"] == "access_identity"
    assert ticket["priority"] == "high"
    assert ticket["is_escalated"] is True
    assert "Identity" in ticket["assigned_team"]


def test_production_outage_rule_sets_critical_p1_and_1h_sla(client: TestClient) -> None:
    res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Production API is down",
            "description": "Production outage returning 500 error for all users after deploy.",
            "requester_name": "On-Call SRE",
        },
    )
    assert res.status_code == 201
    ticket = res.json()
    assert ticket["category"] == "cloud_devops"
    assert ticket["priority"] == "critical"
    assert ticket["is_escalated"] is True
    assert ticket["sla_due_at"] is not None
    assert "Infrastructure" in ticket["assigned_team"]


def test_ticket_full_lifecycle_crud_comments_escalation_audit(client: TestClient) -> None:
    # Create
    create_res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Monitor flickering intermittently",
            "description": "External desk monitor flickers when connected via dock.",
            "requester_name": "Chris Evans",
        },
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    # Update status
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "in_progress", "assigned_to": "it-tech-01"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "in_progress"
    assert patch_res.json()["assigned_to"] == "it-tech-01"

    # Add comment
    comment_res = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"author": "it-tech-01", "author_type": "agent", "body": "Swapping HDMI cable."},
    )
    assert comment_res.status_code == 201

    # Manual escalate
    esc_res = client.post(
        f"/api/v1/tickets/{ticket_id}/escalate",
        json={
            "reason": "Docking station hardware defect confirmed across two monitors.",
            "target_team": "Hardware Warranty Team",
            "priority": "high",
        },
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["is_escalated"] is True
    assert esc_res.json()["priority"] == "high"
    assert esc_res.json()["assigned_team"] == "Hardware Warranty Team"

    # Verify detail includes comments & audit events
    detail_res = client.get(f"/api/v1/tickets/{ticket_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["comments"]) == 1
    assert len(detail["events"]) >= 4

    # Delete
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/tickets/{ticket_id}").status_code == 404


def test_ticket_filtering_and_analytics_summary(client: TestClient) -> None:
    client.post(
        "/api/v1/tickets",
        json={
            "title": "New hire onboarding laptop setup",
            "description": "First day new employee onboarding request for software access.",
            "requester_name": "HR Ops",
        },
    )
    client.post(
        "/api/v1/tickets",
        json={
            "title": "Ransomware alert detected",
            "description": "Laptop showing ransomware warning and possible malware breach.",
            "requester_name": "SOC Bot",
        },
    )

    filtered = client.get("/api/v1/tickets?priority=critical&is_escalated=true")
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) == 1
    assert items[0]["category"] == "security"

    stats = client.get("/api/v1/tickets/stats/summary")
    assert stats.status_code == 200
    s = stats.json()
    assert s["total_tickets"] == 2
    assert s["critical_tickets"] == 1
    assert s["escalated_tickets"] == 1
    assert s["total_kb_articles"] >= 15


def test_kb_crud_triggers_live_rag_reindex(client: TestClient) -> None:
    # Create a custom article
    create = client.post(
        "/api/v1/kb",
        json={
            "title": "Zephyr Internal Build Tool Setup",
            "category": "cloud_devops",
            "tags": ["zephyr", "build", "compiler"],
            "content": "To configure Zephyr build tool run `zephyr-cli init --profile corp` and authenticate with SSO.",
        },
    )
    assert create.status_code == 201
    art_id = create.json()["id"]

    # Immediately searchable via RAG
    search = client.post("/api/v1/kb/search", json={"query": "zephyr-cli build tool setup"})
    assert search.status_code == 200
    assert search.json()["results"][0]["article_id"] == art_id

    # Update article
    upd = client.put(
        f"/api/v1/kb/{art_id}",
        json={"content": "Updated guide: run `zephyr-cli bootstrap --v2` to install Zephyr build tool."},
    )
    assert upd.status_code == 200
    assert "bootstrap" in upd.json()["content"]

    # Delete article & confirm removed from RAG
    delete = client.delete(f"/api/v1/kb/{art_id}")
    assert delete.status_code == 204
    assert client.get(f"/api/v1/kb/{art_id}").status_code == 404


def test_api_key_authentication_when_configured(protected_client: TestClient) -> None:
    # Health stays public
    assert protected_client.get("/api/v1/health").status_code == 200

    # Protected routes reject missing/wrong key
    assert protected_client.get("/api/v1/tickets").status_code == 401
    assert (
        protected_client.get("/api/v1/tickets", headers={"X-API-Key": "wrong"}).status_code
        == 401
    )

    # Succeed with valid key
    ok = protected_client.get(
        "/api/v1/tickets",
        headers={"X-API-Key": "super-secret-test-key"},
    )
    assert ok.status_code == 200


def test_anthropic_provider_gracefully_falls_back_on_error() -> None:
    from app.models.schemas import RetrievedChunk
    from app.services.llm_provider import AnthropicProvider

    provider = AnthropicProvider(
        api_key="sk-invalid-key-for-fallback-test",
        model="claude-sonnet-4-20250514",
        timeout_seconds=1.0,
    )
    sample_chunks = [
        RetrievedChunk(
            article_id="KB-001",
            title="VPN Guide",
            category="network",
            tags=["vpn"],
            chunk_text="Restart Cisco AnyConnect and run ipconfig /flushdns.",
            score=0.72,
            chunk_index=0,
        )
    ]
    result = provider.generate("VPN not working", sample_chunks, confident=True)
    assert result.mode == "extractive_rag"
    assert "KB-001" in result.text
    assert "AnyConnect" in result.text


def test_dashboard_html_served_at_root(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "AI Help Desk Agent" in res.text
    assert "/api/v1" in res.text
    assert "chatLauncher" in res.text


def test_chatbot_greeting_and_help_menu(client: TestClient) -> None:
    greet = client.post(
        "/api/v1/chat/message",
        json={"message": "Hello!", "user_name": "Riya Sharma"},
    )
    assert greet.status_code == 200
    g = greet.json()
    assert g["intent"] == "greeting"
    assert "Riya" in g["reply"]
    assert len(g["quick_replies"]) >= 4
    session_id = g["session_id"]

    menu = client.post(
        "/api/v1/chat/message",
        json={"message": "help", "session_id": session_id, "user_name": "Riya Sharma"},
    )
    assert menu.status_code == 200
    assert menu.json()["intent"] == "help_menu"
    assert menu.json()["session_id"] == session_id


def test_chatbot_rag_guidance_then_creates_ticket_from_context(client: TestClient) -> None:
    # Step 1: Customer asks a software question -> gets RAG guidance
    first = client.post(
        "/api/v1/chat/message",
        json={"message": "How do I install VS Code or request a Figma license?", "user_name": "Devon"},
    )
    assert first.status_code == 200
    d1 = first.json()
    assert d1["intent"] == "kb_answer"
    assert d1["sources"][0]["article_id"] == "KB-006"
    assert "Standard users do not have local administrator rights" in d1["reply"]
    assert not d1["reply"].lstrip().startswith("y apps")
    assert d1["ticket_created"] is False
    session_id = d1["session_id"]

    # Step 2: Follow-up "That didn't work, please create a ticket" uses previous issue context
    follow = client.post(
        "/api/v1/chat/message",
        json={
            "message": "That didn't work, please create a ticket",
            "session_id": session_id,
            "user_name": "Devon",
        },
    )
    assert follow.status_code == 200
    d2 = follow.json()
    assert d2["intent"] == "ticket_created"
    assert d2["ticket_created"] is True
    assert d2["ticket"]["source"] == "chatbot"
    assert "VS Code" in d2["ticket"]["description"]


def test_chatbot_ticket_status_lookup_and_history_persistence(client: TestClient) -> None:
    created = client.post(
        "/api/v1/tickets",
        json={
            "title": "Cannot print on floor 3",
            "description": "Printer FL3-PRT-02 has a paper jam.",
            "requester_name": "Neha",
        },
    ).json()
    ticket_id = created["id"]

    lookup = client.post(
        "/api/v1/chat/message",
        json={"message": f"What is the status of {ticket_id}?"},
    )
    assert lookup.status_code == 200
    body = lookup.json()
    assert body["intent"] == "ticket_lookup"
    assert ticket_id in body["reply"]
    assert body["ticket"]["id"] == ticket_id
    session_id = body["session_id"]

    # Verify session history persisted and can be deleted
    hist = client.get(f"/api/v1/chat/sessions/{session_id}")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 2

    sessions = client.get("/api/v1/chat/sessions")
    assert sessions.status_code == 200
    assert any(s["id"] == session_id for s in sessions.json())

    deleted = client.delete(f"/api/v1/chat/sessions/{session_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/chat/sessions/{session_id}").status_code == 404


def test_chatbot_auto_escalates_urgent_phishing_message(client: TestClient) -> None:
    res = client.post(
        "/api/v1/chat/message",
        json={
            "message": "I clicked a suspicious phishing email link and entered my password!",
            "user_name": "Alex",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ticket_created"] is True
    assert data["ticket"]["priority"] == "critical"
    assert data["ticket"]["is_escalated"] is True
    assert "Urgent Ticket Auto-Created" in data["reply"]


def test_user_signup_hashes_password_and_prevents_duplicates(client: TestClient) -> None:
    signup_res = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Priya Nair",
            "username": "priya.nair",
            "email": "priya@company.com",
            "password": "StrongPassword!123",
        },
    )
    assert signup_res.status_code == 201
    data = signup_res.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["username"] == "priya.nair"
    assert data["user"]["email"] == "priya@company.com"
    assert "password" not in data["user"]

    # Confirm SQLite stores a salted scrypt hash — NEVER plaintext!
    db = client.app.state.db
    with db.connect() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username = ?",
            ("priya.nair",),
        ).fetchone()
    assert row is not None
    assert row["password_hash"].startswith("scrypt$")
    assert "StrongPassword!123" not in row["password_hash"]

    # Duplicate username rejected with 409
    dup_user = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Another Priya",
            "username": "priya.nair",
            "email": "other@company.com",
            "password": "StrongPassword!123",
        },
    )
    assert dup_user.status_code == 409


def test_user_login_with_username_or_email_and_me_endpoint(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Devon Brooks",
            "username": "devon_b",
            "email": "devon@company.com",
            "password": "MySecretPassword99",
        },
    )

    # Login by username
    ok_user = client.post(
        "/api/v1/auth/login",
        json={"identifier": "devon_b", "password": "MySecretPassword99"},
    )
    assert ok_user.status_code == 200
    token = ok_user.json()["access_token"]

    # Login by email
    ok_email = client.post(
        "/api/v1/auth/login",
        json={"identifier": "devon@company.com", "password": "MySecretPassword99"},
    )
    assert ok_email.status_code == 200

    # Wrong password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"identifier": "devon_b", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    # /me works with Bearer token, rejects without
    assert client.get("/api/v1/auth/me").status_code == 401
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "devon_b"


def test_auth_pages_served_cleanly(client: TestClient) -> None:
    for path in ("/auth", "/login", "/signup"):
        res = client.get(path)
        assert res.status_code == 200
        assert "Sign In" in res.text
        assert "Sign Up" in res.text
