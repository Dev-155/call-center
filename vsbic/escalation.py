"""The in-call escalation ladder. See ARCHITECTURE.md §8.2.

This handles the case where the system is *working* but the conversation is
going wrong. It is NOT the failsafe for the system being dead — that is a
carrier-level `*61*` forward to voicemail, which lives below all of this code
and keeps working when none of it is running.

Two rules shape the behaviour:

  * Emergencies bridge to a human at any hour. Everything else respects
    office hours — nobody is woken at 02:00 for an uncategorised call.
  * When uncertain, escalate. A needless transfer costs one interruption;
    a missed tender enquiry costs a job.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime

from .config import TransferRouting, in_office_hours
from .models import TIME_CRITICAL, Category, TransferTarget

__all__ = ["Trigger", "Action", "Decision", "decide"]


class Trigger(enum.StrEnum):
    EMERGENCY = "emergency"                      # Layer 0 fired
    CALLER_ASKED_FOR_HUMAN = "caller_asked_for_human"
    CANNOT_CLASSIFY = "cannot_classify"          # after two attempts
    TIME_CRITICAL_CATEGORY = "time_critical_category"
    REPEATED_MISUNDERSTANDING = "repeated_misunderstanding"
    VALIDATOR_TRIPPED = "validator_tripped"      # blocked twice in one call
    ARABIC_BEYOND_GREETING = "arabic_beyond_greeting"


class Action(enum.StrEnum):
    BRIDGE_NOW = "bridge_now"          # emergency: connect immediately, alert by SMS
    WARM_TRANSFER = "warm_transfer"    # announce, ring ~20s, fall back to message
    TAKE_MESSAGE = "take_message"      # out of hours: log + WhatsApp alert


@dataclass(frozen=True, slots=True)
class Decision:
    action: Action
    target: TransferTarget
    number: str | None
    trigger: Trigger
    speak_first: bool
    review: bool = True

    @property
    def deliverable(self) -> bool:
        """False when we have no number configured for the target role."""
        return self.number is not None


#: Which role each trigger should reach, when nothing better is known.
_DEFAULT_TARGET: dict[Trigger, TransferTarget] = {
    Trigger.EMERGENCY: TransferTarget.DIRECTOR,
    Trigger.CALLER_ASKED_FOR_HUMAN: TransferTarget.DIRECTOR,
    Trigger.CANNOT_CLASSIFY: TransferTarget.DIRECTOR,
    Trigger.TIME_CRITICAL_CATEGORY: TransferTarget.SITE_SUPERVISOR,
    Trigger.REPEATED_MISUNDERSTANDING: TransferTarget.DIRECTOR,
    Trigger.VALIDATOR_TRIPPED: TransferTarget.DIRECTOR,
    Trigger.ARABIC_BEYOND_GREETING: TransferTarget.DIRECTOR,
}

_CATEGORY_TARGET: dict[Category, TransferTarget] = {
    Category.DELIVERY_DRIVER: TransferTarget.SITE_SUPERVISOR,
    Category.AUTHORITY_INSPECTOR: TransferTarget.DIRECTOR,
    Category.SUPPLIER_VENDOR: TransferTarget.PROCUREMENT,
    Category.SUBCONTRACTOR: TransferTarget.PROCUREMENT,
}


def decide(
    trigger: Trigger,
    *,
    category: Category = Category.UNKNOWN,
    routing: TransferRouting | None = None,
    now: datetime | None = None,
) -> Decision:
    """Work out what to do about an in-call problem."""
    routing = routing or TransferRouting.from_env()

    target = _CATEGORY_TARGET.get(category) or _DEFAULT_TARGET[trigger]

    # Emergencies ignore the clock entirely.
    if trigger is Trigger.EMERGENCY:
        return Decision(
            action=Action.BRIDGE_NOW,
            target=TransferTarget.DIRECTOR,
            number=routing.resolve(TransferTarget.DIRECTOR),
            trigger=trigger,
            speak_first=True,
        )

    if in_office_hours(now) or category in TIME_CRITICAL:
        return Decision(
            action=Action.WARM_TRANSFER,
            target=target,
            number=routing.resolve(target),
            trigger=trigger,
            speak_first=True,
        )

    return Decision(
        action=Action.TAKE_MESSAGE,
        target=target,
        number=None,
        trigger=trigger,
        speak_first=False,
    )
