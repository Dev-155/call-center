"""Core types for the VSBIC call assistant.

Deliberately dependency-free so the guardrail layer can be tested without any
vendor SDK, account, or phone line.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime


class Category(enum.StrEnum):
    """Caller categories. See ARCHITECTURE.md §6."""

    EMERGENCY = "emergency"
    NEW_CLIENT_ENQUIRY = "new_client_enquiry"
    EXISTING_PROJECT = "existing_project"
    DELIVERY_DRIVER = "delivery_driver"
    AUTHORITY_INSPECTOR = "authority_inspector"
    APPOINTMENT_REQUEST = "appointment_request"
    SUPPLIER_VENDOR = "supplier_vendor"
    SUBCONTRACTOR = "subcontractor"
    JOB_SEEKER = "job_seeker"
    SPAM_COLD_SALES = "spam_cold_sales"
    UNKNOWN = "unknown"


#: Categories that must reach a human without delay, even mid-sentence.
TIME_CRITICAL: frozenset[Category] = frozenset(
    {Category.EMERGENCY, Category.AUTHORITY_INSPECTOR, Category.DELIVERY_DRIVER}
)


class Outcome(enum.StrEnum):
    BOOKED = "booked"
    MESSAGE_TAKEN = "message_taken"
    TRANSFERRED = "transferred"
    CALLBACK_REQUESTED = "callback_requested"
    EMERGENCY_ESCALATED = "emergency_escalated"
    SPAM = "spam"
    ABANDONED = "abandoned"


class Language(enum.StrEnum):
    EN = "en"
    AR = "ar"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class TransferTarget(enum.StrEnum):
    """Roles, never numbers.

    The caller can request a *role*; the server resolves it to a number from
    config. A caller who asks to be put through to a number they speak aloud
    gets nowhere — otherwise this is a toll-fraud machine.
    """

    SITE_SUPERVISOR = "site_supervisor"
    PROCUREMENT = "procurement"
    ACCOUNTS = "accounts"
    DIRECTOR = "director"


@dataclass(slots=True)
class CallRecord:
    """The shared envelope written for every call. See ARCHITECTURE.md §6.

    This is the product. The conversation is transient; this is what survives.
    """

    call_id: str
    started_at: datetime
    caller_number: str | None = None  # from caller ID — never transcribed
    duration_sec: int = 0
    language: Language = Language.UNKNOWN
    category: Category = Category.UNKNOWN
    category_confidence: float = 0.0
    caller_name: str | None = None
    company: str | None = None
    callback_number: str | None = None  # DTMF-captured — never from speech
    summary: str | None = None
    outcome: Outcome | None = None
    needs_human_review: bool = False
    recording_url: str | None = None
    transcript_url: str | None = None
    validator_blocks: int = 0
    escalation_reason: str | None = None
    payload: dict[str, object] = field(default_factory=dict)

    def flag_for_review(self, reason: str) -> None:
        self.needs_human_review = True
        existing = self.payload.setdefault("review_reasons", [])
        assert isinstance(existing, list)
        existing.append(reason)
