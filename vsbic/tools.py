"""Tool definitions for the live agent.

Plain dicts rather than a framework decorator, because the orchestration
platform is still an open decision (ARCHITECTURE.md D2 — LiveKit vs Vapi).
These schemas feed either one, or a direct Anthropic call, unchanged.

Two properties matter more than anything else here:

1. **`strict: True`** on every tool. Parameters validate exactly, so
   `transfer_call` cannot receive a free-text destination that slipped past
   the enum.

2. **Descriptions say *when* to call, not just what the tool does.** Recent
   Claude models reach for tools conservatively; a prescriptive trigger
   condition in the description measurably raises the should-call rate, and
   this agent's guardrails depend on tools actually being invoked.

Note what is absent: there is no tool that reads prior calls, looks up a
client, sends an email, or dials a number supplied by the caller.
"""

from __future__ import annotations

from typing import Any

from .knowledge import topics
from .models import Category, TransferTarget

__all__ = ["TOOLS", "tool_names"]


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


LOOKUP_INFO = _tool(
    "lookup_info",
    "Retrieve the approved wording for a topic. Call this whenever the caller asks "
    "anything factual about VSBIC — what we do, where we are, opening hours, how to "
    "register as a supplier. Never answer such questions from your own knowledge; if "
    "the topic you need is not in the list, do not guess — tell the caller someone "
    "will confirm it.",
    {
        "topic": {
            "type": "string",
            "enum": list(topics()),
            "description": "The topic to retrieve.",
        }
    },
    ["topic"],
)

CHECK_AVAILABILITY = _tool(
    "check_availability",
    "Look up free slots for a site visit. Call this BEFORE mentioning any date or time "
    "to the caller. You may only speak dates this tool has returned — inventing one is "
    "a serious error, and the system will block it.",
    {
        "date_from": {"type": "string", "description": "Earliest date, YYYY-MM-DD."},
        "date_to": {"type": "string", "description": "Latest date, YYYY-MM-DD."},
    },
    ["date_from", "date_to"],
)

BOOK_PROVISIONAL = _tool(
    "book_provisional",
    "Reserve a PROVISIONAL site visit. Call this once the caller has agreed to a slot "
    "returned by check_availability. The booking is tentative until a member of the team "
    "confirms it — say so to the caller. Never describe a booking as confirmed.",
    {
        "start_iso": {"type": "string", "description": "Slot start, ISO 8601 with offset."},
        "duration_min": {"type": "integer", "description": "Duration in minutes."},
        "purpose": {"type": "string", "description": "Short reason, e.g. 'fit-out enquiry'."},
        "site_area": {"type": "string", "description": "Area or emirate, e.g. 'Al Quoz'."},
        "caller_name": {"type": "string"},
        "callback_number": {
            "type": "string",
            "description": "E.164. MUST come from capture_number_dtmf, never from speech.",
        },
    },
    ["start_iso", "duration_min", "purpose", "site_area", "caller_name", "callback_number"],
)

CAPTURE_NUMBER_DTMF = _tool(
    "capture_number_dtmf",
    "Ask the caller to type a phone number on their keypad. Use this for EVERY phone "
    "number, reference and LPO number. Never transcribe digits from speech — speech "
    "recognition gets structured numbers wrong roughly half the time, so a number you "
    "heard is not a number you have.",
    {
        "prompt_text": {
            "type": "string",
            "description": "What to say, e.g. 'Please type your mobile number, then press hash.'",
        }
    },
    ["prompt_text"],
)

TRANSFER_CALL = _tool(
    "transfer_call",
    "Put the caller through to a person. Call this when the caller asks for a human, "
    "when you cannot work out what they need after two attempts, or when they are an "
    "authority inspector or a driver blocked at a site gate. Outside office hours this "
    "will take a message instead — that is handled for you.",
    {
        "destination": {
            "type": "string",
            "enum": [str(t) for t in TransferTarget],
            "description": "The ROLE to reach. You cannot dial an arbitrary number.",
        },
        "reason": {"type": "string", "description": "Logged, not spoken to the caller."},
    },
    ["destination", "reason"],
)

LOG_ENQUIRY = _tool(
    "log_enquiry",
    "Record what the caller wanted. Call this before ending EVERY call, including calls "
    "you could not help with and calls you believe are spam. This record is the whole "
    "point of the system — a call that ends without one is a call that never happened.",
    {
        "category": {"type": "string", "enum": [str(c) for c in Category]},
        "caller_name": {"type": "string"},
        "company": {"type": "string"},
        "notes": {"type": "string", "description": "Plain summary of the request."},
    },
    ["category", "caller_name", "company", "notes"],
)

REQUEST_CALLBACK = _tool(
    "request_callback",
    "Flag that a human must call this person back. Use this whenever you are unsure, "
    "whenever the caller is speaking Arabic beyond a simple greeting, and whenever the "
    "caller sounds unhappy. Preferring a callback over guessing is always the right "
    "trade — nobody is annoyed by a call back, but a wrong answer costs work.",
    {
        "reason": {"type": "string"},
        "language": {"type": "string", "enum": ["en", "ar"]},
    },
    ["reason", "language"],
)


TOOLS: list[dict[str, Any]] = [
    LOOKUP_INFO,
    CHECK_AVAILABILITY,
    BOOK_PROVISIONAL,
    CAPTURE_NUMBER_DTMF,
    TRANSFER_CALL,
    LOG_ENQUIRY,
    REQUEST_CALLBACK,
]


def tool_names() -> tuple[str, ...]:
    return tuple(t["name"] for t in TOOLS)
