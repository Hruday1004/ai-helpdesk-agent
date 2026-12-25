"""Rule-based IT ticket triage, categorization, priority scoring, SLA, and escalation engine.

Produces explainable, auditable decisions so IT teams understand *why* every ticket
was categorized, prioritized, routed, or escalated.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from app.models.schemas import TicketCategory, TicketPriority, TriageDecision

SLA_HOURS_BY_PRIORITY: Dict[TicketPriority, int] = {
    TicketPriority.CRITICAL: 1,
    TicketPriority.HIGH: 4,
    TicketPriority.MEDIUM: 24,
    TicketPriority.LOW: 72,
}

DEFAULT_TEAM_BY_CATEGORY: Dict[TicketCategory, str] = {
    TicketCategory.SECURITY: "Security Operations (SecOps)",
    TicketCategory.NETWORK: "Network & Connectivity",
    TicketCategory.ACCESS_IDENTITY: "Identity & Access Management",
    TicketCategory.EMAIL_COLLAB: "Messaging & Collaboration",
    TicketCategory.HARDWARE: "Endpoint & Hardware Logistics",
    TicketCategory.SOFTWARE: "Service Desk Tier 2",
    TicketCategory.CLOUD_DEVOPS: "Infrastructure & SRE",
    TicketCategory.ONBOARDING: "People IT & Onboarding",
    TicketCategory.GENERAL: "Service Desk Tier 1",
}

CATEGORY_KEYWORDS: Dict[TicketCategory, List[Tuple[str, float]]] = {
    TicketCategory.SECURITY: [
        ("phishing", 3.5),
        ("ransomware", 4.0),
        ("malware", 3.5),
        ("virus", 3.0),
        ("breach", 4.0),
        ("hacked", 3.8),
        ("compromised", 3.5),
        ("data leak", 4.0),
        ("unauthorized access", 3.5),
        ("suspicious email", 3.0),
        ("mfa fatigue", 3.5),
        ("unexpected mfa", 3.2),
        ("security incident", 3.8),
        ("trojan", 3.5),
        ("spoofed", 2.8),
    ],
    TicketCategory.CLOUD_DEVOPS: [
        ("production down", 4.0),
        ("prod down", 4.0),
        ("database outage", 4.0),
        ("api outage", 3.5),
        ("ci/cd", 2.8),
        ("pipeline", 2.2),
        ("kubernetes", 2.8),
        ("docker", 2.0),
        ("aws", 2.4),
        ("gcp", 2.4),
        ("azure", 2.4),
        ("github", 2.4),
        ("ssh key", 2.5),
        ("deployment", 2.3),
        ("500 error", 2.8),
        ("sev1", 3.8),
        ("database", 2.0),
        ("server down", 3.5),
    ],
    TicketCategory.NETWORK: [
        ("vpn", 3.5),
        ("anyconnect", 3.2),
        ("wireguard", 3.2),
        ("wifi", 3.0),
        ("wi-fi", 3.0),
        ("ethernet", 2.8),
        ("dns", 2.5),
        ("firewall", 2.8),
        ("no internet", 3.0),
        ("network", 2.0),
        ("corp-secure", 3.2),
        ("proxy", 2.4),
        ("gateway", 2.4),
        ("timeout", 1.5),
    ],
    TicketCategory.ACCESS_IDENTITY: [
        ("mfa", 3.2),
        ("2fa", 3.2),
        ("okta", 3.0),
        ("authenticator", 3.0),
        ("password", 2.8),
        ("locked out", 3.4),
        ("account lock", 3.4),
        ("sso", 2.8),
        ("login", 2.0),
        ("sign in", 2.0),
        ("totp", 3.0),
        ("recovery code", 2.8),
        ("expired password", 3.0),
        ("active directory", 2.8),
        ("access denied", 2.5),
    ],
    TicketCategory.EMAIL_COLLAB: [
        ("outlook", 3.0),
        ("gmail", 3.0),
        ("email", 2.3),
        ("calendar", 2.5),
        ("mailbox", 2.8),
        ("zoom", 2.8),
        ("teams", 2.6),
        ("slack", 2.5),
        ("microphone", 2.5),
        ("webcam", 2.5),
        ("camera", 2.2),
        ("screen share", 2.5),
        ("attachment", 2.2),
    ],
    TicketCategory.HARDWARE: [
        ("laptop", 2.5),
        ("battery", 2.8),
        ("keyboard", 2.8),
        ("mouse", 2.6),
        ("monitor", 2.8),
        ("printer", 3.2),
        ("print job", 3.2),
        ("printing", 2.8),
        ("scanner", 2.8),
        ("paper jam", 3.5),
        ("toner", 3.0),
        ("headset", 2.5),
        ("dock", 2.5),
        ("broken screen", 3.4),
        ("swollen", 3.6),
        ("blue screen", 3.2),
        ("bsod", 3.4),
        ("overheating", 2.8),
        ("hardware", 2.5),
    ],
    TicketCategory.SOFTWARE: [
        ("install", 2.4),
        ("license", 2.8),
        ("software", 2.3),
        ("vscode", 2.5),
        ("figma", 2.5),
        ("jetbrains", 2.5),
        ("adobe", 2.5),
        ("admin rights", 3.0),
        ("onedrive", 2.8),
        ("google drive", 2.8),
        ("sharepoint", 2.6),
        ("deleted file", 3.2),
        ("restore", 2.4),
        ("backup", 2.5),
        ("update", 1.5),
        ("crash", 2.0),
    ],
    TicketCategory.ONBOARDING: [
        ("onboarding", 3.5),
        ("new hire", 3.5),
        ("first day", 3.2),
        ("new employee", 3.4),
        ("starter", 2.8),
        ("equipment request", 2.4),
    ],
}

CRITICAL_PATTERNS = [
    (r"\b(ransomware|data breach|data leak|compromised|malware|hacked)\b", "Security breach/compromise indicator detected"),
    (
        r"(?=.*\b(phishing|suspicious email)\b)(?=.*\b(clicked|entered\s+(my\s+)?(corporate\s+)?password|credentials|logged in|opened attachment)\b)",
        "Possible phishing credential or attachment exposure",
    ),
    (r"\b(production|prod|database|api|payment|website)\s+(is\s+)?(down|outage|offline|unavailable)\b", "Production/critical system outage"),
    (r"\b(sev\s*1|p1|critical outage|company[- ]wide outage|all users unable)\b", "Explicit Sev1/company-wide outage impact"),
    (r"\b(swollen battery|smoking|fire|sparks)\b", "Physical hardware safety hazard"),
]

HIGH_PATTERNS = [
    (r"\b(locked out|cannot login|can't login|unable to login|unable to access|can't connect)\b", "User blocked from logging in or working"),
    (r"\b(phishing|suspicious email|unexpected mfa|mfa fatigue)\b", "Potential security threat requiring urgent review"),
    (r"\b(vpn).*(fail|down|error|timeout|broken|not working)\b", "VPN outage blocking remote work"),
    (r"\b(mfa|2fa|authenticator).*(reset|lost|new phone|broken|locked)\b", "MFA recovery requires identity verification"),
    (r"\b(entire team|multiple users|whole floor|everyone|all staff|department)\b", "Multi-user operational impact"),
    (r"\b(urgent|asap|immediately|blocked|deadline today|client presentation)\b", "Time-critical business urgency"),
    (r"\b(bsod|blue screen|won't turn on|wont boot|laptop dead|damaged laptop)\b", "Major hardware failure affecting productivity"),
]

LOW_PATTERNS = [
    (r"\b(how do i|how to|where is|what is|can you explain|policy|checklist|guide)\b", "Informational / how-to inquiry"),
    (r"\b(new monitor|ergonomic|license request|feature request|when convenient|no rush)\b", "Standard non-urgent request"),
]


class TriageService:
    """Deterministic rule-based triage engine producing explainable routing decisions."""

    def classify_category(self, text: str) -> Tuple[TicketCategory, float, List[str]]:
        lowered = text.lower()
        scores: Dict[TicketCategory, float] = {}
        hits: Dict[TicketCategory, List[str]] = {}

        for category, rules in CATEGORY_KEYWORDS.items():
            total = 0.0
            matched: List[str] = []
            for keyword, weight in rules:
                if keyword in lowered:
                    total += weight
                    matched.append(keyword)
            if total > 0:
                scores[category] = total
                hits[category] = matched

        if not scores:
            return TicketCategory.GENERAL, 0.35, ["No specialized category keywords matched; defaulted to general."]

        best_category = max(scores, key=lambda c: scores[c])
        best_score = scores[best_category]
        confidence = min(0.98, round(0.45 + (best_score / 10.0), 2))
        matched_str = ", ".join(hits[best_category][:4])
        return best_category, confidence, [f"Category '{best_category.value}' matched keywords: {matched_str}."]

    def evaluate(
        self,
        text: str,
        *,
        rag_confidence: Optional[float] = None,
        rag_threshold: float = 0.18,
        explicit_category: Optional[TicketCategory] = None,
        explicit_priority: Optional[TicketPriority] = None,
    ) -> TriageDecision:
        """Analyze issue text and return category, priority, SLA, team, and escalation decision."""
        lowered = text.lower()
        reasons: List[str] = []

        # 1. Category
        inferred_cat, cat_conf, cat_reasons = self.classify_category(text)
        category = explicit_category or inferred_cat
        if explicit_category:
            reasons.append(f"Category explicitly provided as '{explicit_category.value}'.")
        else:
            reasons.extend(cat_reasons)

        # 2. Priority scoring
        inferred_priority = TicketPriority.MEDIUM
        matched_critical = False
        matched_high = False

        for pattern, reason in CRITICAL_PATTERNS:
            if re.search(pattern, lowered):
                inferred_priority = TicketPriority.CRITICAL
                matched_critical = True
                reasons.append(f"Priority P1 rule: {reason}.")
                break

        if not matched_critical:
            for pattern, reason in HIGH_PATTERNS:
                if re.search(pattern, lowered):
                    inferred_priority = TicketPriority.HIGH
                    matched_high = True
                    reasons.append(f"Priority P2 rule: {reason}.")
                    break

        if not matched_critical and not matched_high:
            for pattern, reason in LOW_PATTERNS:
                if re.search(pattern, lowered):
                    inferred_priority = TicketPriority.LOW
                    reasons.append(f"Priority P4 rule: {reason}.")
                    break
            else:
                reasons.append("Priority P3 default: standard single-user support issue.")

        priority = explicit_priority or inferred_priority
        if explicit_priority:
            reasons.append(f"Priority explicitly overridden to '{explicit_priority.value}'.")

        # 3. Routing & SLA
        assigned_team = DEFAULT_TEAM_BY_CATEGORY.get(category, "Service Desk Tier 1")
        sla_hours = SLA_HOURS_BY_PRIORITY[priority]

        # 4. Escalation rules
        should_escalate = False
        escalation_reason: Optional[str] = None

        if priority == TicketPriority.CRITICAL:
            should_escalate = True
            escalation_reason = f"Automatic P1 critical escalation to {assigned_team}."
        elif category == TicketCategory.SECURITY and priority in (TicketPriority.CRITICAL, TicketPriority.HIGH):
            should_escalate = True
            escalation_reason = "Security incident requires immediate SecOps triage."
        elif category == TicketCategory.ACCESS_IDENTITY and re.search(
            r"\b(mfa|2fa|authenticator).*(reset|lost|locked|new phone)\b", lowered
        ):
            should_escalate = True
            escalation_reason = "MFA reset cannot be automated; requires live identity verification by IAM."
        elif (
            rag_confidence is not None
            and rag_confidence < rag_threshold
            and priority == TicketPriority.HIGH
        ):
            should_escalate = True
            escalation_reason = (
                f"High-priority issue with low KB confidence ({rag_confidence:.2f} < {rag_threshold:.2f})."
            )

        if should_escalate and escalation_reason:
            reasons.append(f"Escalation triggered: {escalation_reason}")

        return TriageDecision(
            category=category,
            priority=priority,
            sla_hours=sla_hours,
            assigned_team=assigned_team,
            should_escalate=should_escalate,
            escalation_reason=escalation_reason,
            reasons=reasons,
            confidence=cat_conf,
        )
