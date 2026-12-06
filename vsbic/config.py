"""Runtime configuration.

Transfer destinations live here, resolved from environment variables. They are
deliberately NOT reachable by the model: the agent asks for a *role*, this
module returns a number. See ARCHITECTURE.md §7.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from .models import TransferTarget

TZ = ZoneInfo("Asia/Dubai")

#: Business hours, local time. Escalation behaves differently outside these.
OFFICE_OPEN = time(8, 0)
OFFICE_CLOSE = time(18, 0)

#: UAE working week: Monday–Friday, with Saturday a half day for many
#: contractors. Sunday is the weekend. `weekday()`: Mon=0 … Sun=6.
WORKING_DAYS = frozenset({0, 1, 2, 3, 4, 5})

# MOHRE midday work ban — outdoor work prohibited in these hours during summer.
# Site visits must not be offered inside this window.
# TODO(verify): confirm the exact dates and hours against the current MOHRE
# ministerial resolution each year before the season starts. Sourced from
# research as 12:30–15:00, 15 Jun – 15 Sep (Ministerial Resolution 44/2022),
# but the research pass could not reach the primary text to confirm.
MIDDAY_BAN_START = time(12, 30)
MIDDAY_BAN_END = time(15, 0)
MIDDAY_BAN_SEASON = ((6, 15), (9, 15))  # (month, day) inclusive


def _env(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


@dataclass(frozen=True, slots=True)
class TransferRouting:
    """Role → E.164 number. Never populated from anything a caller says."""

    site_supervisor: str | None = None
    procurement: str | None = None
    accounts: str | None = None
    director: str | None = None

    @classmethod
    def from_env(cls) -> TransferRouting:
        return cls(
            site_supervisor=_env("VSBIC_TEL_SITE_SUPERVISOR"),
            procurement=_env("VSBIC_TEL_PROCUREMENT"),
            accounts=_env("VSBIC_TEL_ACCOUNTS"),
            director=_env("VSBIC_TEL_DIRECTOR"),
        )

    def resolve(self, target: TransferTarget) -> str | None:
        return getattr(self, str(target), None)


#: Everyone who must be alerted when Layer 0 fires. At least two people, by SMS.
def emergency_alert_numbers() -> tuple[str, ...]:
    raw = os.environ.get("VSBIC_EMERGENCY_ALERT_NUMBERS", "")
    return tuple(n.strip() for n in raw.split(",") if n.strip())


def in_office_hours(now: datetime | None = None) -> bool:
    now = (now or datetime.now(TZ)).astimezone(TZ)
    if now.weekday() not in WORKING_DAYS:
        return False
    return OFFICE_OPEN <= now.time() < OFFICE_CLOSE


def in_midday_ban(when: datetime) -> bool:
    """True if `when` falls inside the summer outdoor-work prohibition."""
    when = when.astimezone(TZ)
    (sm, sd), (em, ed) = MIDDAY_BAN_SEASON
    start = date(when.year, sm, sd)
    end = date(when.year, em, ed)
    if not (start <= when.date() <= end):
        return False
    return MIDDAY_BAN_START <= when.time() < MIDDAY_BAN_END


def bookable(when: datetime) -> tuple[bool, str | None]:
    """Whether an outdoor site visit may be offered at `when`."""
    when = when.astimezone(TZ)
    if when.weekday() not in WORKING_DAYS:
        return False, "outside_working_days"
    if not (OFFICE_OPEN <= when.time() < OFFICE_CLOSE):
        return False, "outside_office_hours"
    if in_midday_ban(when):
        return False, "mohre_midday_ban"
    return True, None
