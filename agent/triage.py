"""
Ticket Triage Agent
-------------------
Screens an incoming support ticket for an events / ticketing platform,
produces a structured, confidence-scored routing decision, and sends
low-confidence tickets to a human instead of guessing.

Design goals:
  1. Structured output   - every decision is machine-readable JSON.
  2. Human-in-the-loop    - low confidence => route to a human agent.
  3. Provider-agnostic    - runs in MOCK mode with no API key; flips to
                            real Claude when ANTHROPIC_API_KEY is set.

This mirrors the core loop of a ticketing support operation: the AI does
the first pass (categorize, prioritize, draft a reply), and a human steps
in exactly where the AI is unsure or the stakes are high.
"""

from __future__ import annotations
import os
import re
import json
from dataclasses import dataclass, asdict


# ----------------------------- Config ---------------------------------------

# Below this confidence, we DO NOT auto-resolve. Route to a human.
HUMAN_REVIEW_THRESHOLD = 0.70

# Categories the agent is allowed to assign.
CATEGORIES = ("access", "refund", "billing", "event_change", "technical", "other")

# Priority levels.
PRIORITIES = ("urgent", "normal", "low")

# Categories that always go to a human regardless of confidence
# (money and access-at-door are high-stakes for a live event).
ALWAYS_ESCALATE = {"refund", "billing"}


# ----------------------------- Data model -----------------------------------

@dataclass
class Triage:
    category: str
    priority: str
    confidence: float
    suggested_reply: str
    route_to_human: bool
    reason: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


# ----------------------------- The agent ------------------------------------

SYSTEM_PROMPT = """You are a support triage agent for an events and ticketing platform.
Given a support TICKET, classify and route it.

Return ONLY a JSON object (no markdown, no preamble) with these keys:
- "category": one of "access", "refund", "billing", "event_change", "technical", "other"
- "priority": one of "urgent", "normal", "low"
   (a guest locked out of an event happening now is urgent; a general question is low)
- "confidence": number 0.0-1.0 (how confident YOU are in this classification)
- "suggested_reply": one short, friendly reply the support team could send
- "reason": one short sentence explaining the classification

Be conservative with confidence: if the ticket is vague, emotional, or could fit
several categories, lower your confidence. Do not invent order details."""


def _user_prompt(ticket: str) -> str:
    return f"TICKET:\n{ticket}\n\nReturn the JSON triage now."


def _call_claude(ticket: str) -> dict:
    """Real Claude call. Only used when ANTHROPIC_API_KEY is present."""
    import anthropic
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=800,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _user_prompt(ticket)}],
    )
    return _extract_json(resp.content[0].text)


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError(f"No JSON in model output: {text[:200]}")
    return json.loads(m.group(0))


# --- Mock mode: deterministic keyword rules so it runs with no API key -------

_RULES = [
    ("access",      ["can't get in", "cant get in", "locked out", "qr", "scan", "entry",
                     "at the door", "won't let me in", "not on the list", "check in"]),
    ("refund",      ["refund", "money back", "cancel my ticket", "reimburse", "charge back"]),
    ("billing",     ["charged twice", "double charge", "payment failed", "card declined",
                     "invoice", "receipt", "overcharged"]),
    ("event_change",["reschedule", "new date", "time changed", "venue changed", "moved",
                     "postponed", "location change"]),
    ("technical",   ["app crash", "error", "bug", "won't load", "cant load", "broken link",
                     "page not loading", "glitch"]),
]

_URGENT = ["now", "right now", "at the door", "outside", "tonight", "starting",
           "happening now", "can't get in", "cant get in", "locked out"]

_REPLIES = {
    "access":       "So sorry you're having trouble getting in! Can you share the email you used to RSVP? We'll get your entry sorted right away.",
    "refund":       "Thanks for reaching out about a refund. I'm looping in a teammate who can review your order and take care of this for you.",
    "billing":      "Sorry about the billing trouble. A teammate will review the charge on your order and follow up shortly.",
    "event_change": "Thanks for checking in! Here are the latest event details, and let us know if you have any questions.",
    "technical":    "Sorry about that glitch! Could you tell us your device and what screen you saw the error on? We'll dig in.",
    "other":        "Thanks for reaching out! A member of our team will follow up shortly.",
}


def _mock_triage(ticket: str) -> dict:
    t = ticket.lower()

    category, hits = "other", 0
    for cat, kws in _RULES:
        c = sum(1 for k in kws if k in t)
        if c > hits:
            category, hits = cat, c

    priority = "urgent" if any(k in t for k in _URGENT) else ("low" if hits == 0 else "normal")

    # Confidence: more keyword hits + longer ticket => more confident.
    kw_signal = min(hits / 2.0, 1.0)
    len_signal = min(len(ticket) / 160.0, 1.0)
    confidence = round(0.45 + 0.4 * kw_signal + 0.15 * len_signal, 2)
    confidence = min(confidence, 1.0)

    return {
        "category": category,
        "priority": priority,
        "confidence": confidence,
        "suggested_reply": _REPLIES[category],
        "reason": f"Matched {hits} signal(s) for '{category}'.",
    }


# ----------------------------- Entry point ----------------------------------

def triage(ticket: str) -> Triage:
    use_real = bool(os.getenv("ANTHROPIC_API_KEY"))
    raw = _call_claude(ticket) if use_real else _mock_triage(ticket)

    category = raw.get("category", "other")
    if category not in CATEGORIES:
        category = "other"
    priority = raw.get("priority", "normal")
    if priority not in PRIORITIES:
        priority = "normal"
    confidence = _clamp(raw.get("confidence", 0.0))

    # Route to a human on low confidence OR high-stakes category.
    route = confidence < HUMAN_REVIEW_THRESHOLD or category in ALWAYS_ESCALATE
    reason = raw.get("reason", "")
    if category in ALWAYS_ESCALATE:
        reason = (reason + " High-stakes category — routed to a human.").strip()

    return Triage(
        category=category,
        priority=priority,
        confidence=confidence,
        suggested_reply=raw.get("suggested_reply", _REPLIES.get(category, _REPLIES["other"])),
        route_to_human=route,
        reason=reason,
    )


def _clamp(x, lo=0.0, hi=1.0) -> float:
    try:
        return max(lo, min(hi, float(x)))
    except (TypeError, ValueError):
        return 0.0
