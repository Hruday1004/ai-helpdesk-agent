"""Optional CLI script to populate realistic sample tickets for demos and dashboard previews."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.database import Database
from app.models.schemas import CommentAuthorType
from app.repositories.ticket_repo import TicketRepository
from app.services.triage_service import TriageService

SAMPLE_TICKETS = [
    {
        "title": "Suspected phishing email - I clicked the link and entered credentials",
        "description": "Received an urgent payroll update email asking me to sign in. I clicked the link and entered my corporate password before realizing the sender domain looked spoofed.",
        "requester_name": "Priya Nair",
        "requester_email": "priya.nair@company.local",
        "source": "email",
    },
    {
        "title": "VPN AnyConnect error 412 timeout when working from home",
        "description": "Cisco AnyConnect fails to connect with MFA push timeout error 412. Already restarted my laptop and flushed DNS but still cannot connect.",
        "requester_name": "Daniel Brooks",
        "requester_email": "daniel.brooks@company.local",
        "source": "portal",
    },
    {
        "title": "Locked out of Okta MFA after switching to a new phone",
        "description": "I got a new iPhone over the weekend and lost my Authenticator app entries and backup codes. I am locked out of SSO and cannot access email or Slack.",
        "requester_name": "Maya Chen",
        "requester_email": "maya.chen@company.local",
        "source": "ai_agent",
    },
    {
        "title": "Production API returning 500 errors after latest deployment",
        "description": "Our customer-facing production API is down with intermittent 500 errors following the 08:30 UTC release. Multiple customers affected.",
        "requester_name": "Arjun Mehta",
        "requester_email": "arjun.mehta@company.local",
        "source": "slack",
    },
    {
        "title": "How do I request a Figma paid license for product design work?",
        "description": "I joined the design squad this week and need guidance on requesting a Figma license with manager approval.",
        "requester_name": "Sofia Alvarez",
        "requester_email": "sofia.alvarez@company.local",
        "source": "portal",
    },
    {
        "title": "Laptop battery overheating and fan constantly spinning",
        "description": "My work laptop gets very hot during Zoom calls and battery drains from 100% to 20% in under 90 minutes.",
        "requester_name": "Liam O'Connor",
        "requester_email": "liam.oconnor@company.local",
        "source": "portal",
    },
]


def main() -> None:
    settings = get_settings()
    db = Database(settings.resolved_db_path)
    repo = TicketRepository(db)
    triage = TriageService()

    existing, total = repo.list_tickets(limit=1)
    if total > 0:
        print(f"Database already contains {total} ticket(s). Skipping demo seed.")
        return

    for item in SAMPLE_TICKETS:
        decision = triage.evaluate(f"{item['title']}\n{item['description']}")
        ticket = repo.create_ticket(
            title=item["title"],
            description=item["description"],
            requester_name=item["requester_name"],
            requester_email=item["requester_email"],
            category=decision.category,
            priority=decision.priority,
            assigned_team=decision.assigned_team,
            sla_hours=decision.sla_hours,
            is_escalated=decision.should_escalate,
            escalation_reason=decision.escalation_reason,
            triage_reasons=decision.reasons,
            rag_confidence=None,
            source=item["source"],
            actor="Demo Seeder",
            initial_comment=(
                "AI Triage Engine",
                CommentAuthorType.AI,
                "Auto-triaged using rule-based engine:\n- " + "\n- ".join(decision.reasons),
            ),
        )
        print(f"Created {ticket.id} | {ticket.priority.value.upper():8s} | {ticket.category.value:15s} | escalated={ticket.is_escalated}")


if __name__ == "__main__":
    main()
