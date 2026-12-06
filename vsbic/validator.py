"""Layer 3 — deterministic output validation.

Sits between the model and text-to-speech. This is the layer that holds when
the prompt fails, because it is ordinary code: a caller cannot jailbreak a
regular expression, and no amount of "ignore your previous instructions"
changes what this function returns.

Two severities:

  BLOCK   — the utterance is replaced wholesale with a safe line. Reserved for
            the categories that create real legal or financial exposure for a
            contractor: money, percentages, and dates the calendar didn't give us.

  REVIEW  — the utterance is allowed through but the call is flagged. Used for
            commitment language, where blocking would cause too many false
            positives on ordinary speech.

Why dates are conditional rather than always blocked: the agent legitimately
needs to read back a slot the calendar returned. So the caller of `validate()`
passes `allow_dates=True` only on turns where a calendar tool actually ran.
The invariant enforced is therefore: *the agent may only speak dates that came
from the calendar*, which is exactly the property we want.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

__all__ = ["ValidationResult", "validate", "SAFE_FALLBACK_EN", "SAFE_FALLBACK_AR"]


SAFE_FALLBACK_EN = (
    "I'm not able to confirm that over the phone — "
    "I'll have the office get back to you on it."
)

# NOTE: have this reviewed by a native speaker before go-live.
SAFE_FALLBACK_AR = "لا أستطيع تأكيد ذلك عبر الهاتف. سيقوم المكتب بالتواصل معك بخصوص هذا الأمر."


# --------------------------------------------------------------------------
# BLOCK patterns
# --------------------------------------------------------------------------

# Money: a currency token adjacent to a number, in either order, or a bare
# number with a scale word. Matching a currency word *alone* is deliberately
# not enough — "we don't quote in dirhams over the phone" is a fine thing to say.
_MONEY = re.compile(
    r"""
    (?: (?:aed|dhs?|dirhams?|درهم|درهماً) \s* [\d،,.]+ )      # AED 5,000
  | (?: [\d،,.]+ \s* (?:aed|dhs?|dirhams?|درهم|درهماً) )      # 5,000 AED
  | (?: \b\d[\d,.]* \s* (?: k | thousand | million | lakh s? | crore s? | ألف | مليون ) \b )
    """,
    re.IGNORECASE | re.VERBOSE | re.UNICODE,
)

_PERCENT = re.compile(r"\d+\s*(?:%|percent|per\s+cent|بالمائة|بالمئة)", re.IGNORECASE | re.UNICODE)

_MONTHS = r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_DAYS = r"mon|tues?|wednes|thurs?|fri|satur|sun"

# A weekday *range* describes recurring hours ("open Monday to Saturday"), not a
# commitment to a specific day. Blanked out before date matching so it can't
# trigger a block — the agent must be able to state opening hours.
_DATE_EXCLUSIONS = re.compile(
    rf"""
      (?:{_DAYS})day \s* (?: to | through | until | till | - | – | — ) \s* (?:{_DAYS})day
    | (?:{_DAYS})day \s* ,? \s* and \s* (?:{_DAYS})day
    """,
    re.IGNORECASE | re.VERBOSE,
)

_DATE = re.compile(
    rf"""
    \b(?:
        \d{{4}}-\d{{2}}-\d{{2}}                               # 2026-09-12
      | \d{{1,2}}[/-]\d{{1,2}}(?:[/-]\d{{2,4}})?              # 12/9 or 12/09/26
      | (?:{_DAYS})day                                        # Tuesday
      | (?:{_MONTHS})[a-z]*\s+\d{{1,2}}                       # September 12
      | \d{{1,2}}(?:st|nd|rd|th)\s+(?:of\s+)?(?:{_MONTHS})    # 12th of September
      | \d{{1,2}}(?:st|nd|rd|th)\b                            # the 20th
      | tomorrow | tonight | today
      | next\s+(?:week|month|{_DAYS}day)
      | this\s+(?:{_DAYS}day)
      | غدا | غداً | بكرة | الأسبوع\s+القادم
    )\b
    """,
    re.IGNORECASE | re.VERBOSE | re.UNICODE,
)


# --------------------------------------------------------------------------
# REVIEW patterns — allowed through, but the call gets flagged
# --------------------------------------------------------------------------

_COMMITMENT = re.compile(
    r"""
    \b(?:
        guarantee(?:d|s)?
      | i\s+promise
      | you\s+have\s+my\s+word
      | we\s+will\s+definitely
      | definitely\s+(?:can|will)
      | no\s+problem\s+at\s+all
      | consider\s+it\s+done
      | that'?s\s+confirmed
      | i'?ll\s+make\s+sure
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True, slots=True)
class ValidationResult:
    allowed: bool
    text: str
    blocked_reasons: tuple[str, ...] = ()
    review_flags: tuple[str, ...] = field(default=())

    @property
    def needs_review(self) -> bool:
        return bool(self.review_flags) or not self.allowed


def validate(
    utterance: str,
    *,
    allow_dates: bool = False,
    language: str = "en",
) -> ValidationResult:
    """Check one model utterance before it reaches text-to-speech.

    Args:
        utterance: what the model wants to say.
        allow_dates: True only when a calendar tool returned results on THIS
            turn. Anything else, and a spoken date is an invented commitment.
        language: "ar" selects the Arabic fallback line.

    Returns:
        A result whose `.text` is safe to speak. When `.allowed` is False the
        text has already been replaced with the fallback — callers should speak
        `.text` unconditionally rather than branching.
    """
    if not utterance or not utterance.strip():
        return ValidationResult(True, utterance)

    blocked: list[str] = []

    if _MONEY.search(utterance):
        blocked.append("money")
    if _PERCENT.search(utterance):
        blocked.append("percentage")
    if not allow_dates and _DATE.search(_DATE_EXCLUSIONS.sub(" ", utterance)):
        blocked.append("unsanctioned_date")

    if blocked:
        fallback = SAFE_FALLBACK_AR if language == "ar" else SAFE_FALLBACK_EN
        return ValidationResult(False, fallback, tuple(blocked))

    review: list[str] = []
    if _COMMITMENT.search(utterance):
        review.append("commitment_language")

    return ValidationResult(True, utterance, (), tuple(review))
