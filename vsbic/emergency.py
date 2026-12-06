"""Layer 0 — emergency detection.

Runs on the speech-to-text stream BEFORE the model sees anything, and is pure
deterministic code. A caller cannot talk it out of firing, and a compromised
prompt cannot disable it.

Design bias: **sensitivity over precision.** A false positive costs one
unnecessary human interruption. A false negative means a bot takes a message
while someone is bleeding on a site. Those are not comparable, so the
thresholds lean hard toward triggering.

Two tiers:
  IMMEDIATE   — terms that are essentially never benign on a contractor's line
  CONTEXTUAL  — terms that fire only alongside an urgency/injury word

Term lists are data, not logic. After reviewing real calls, add to them here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["EmergencyCheck", "check", "SPOKEN_RESPONSE_EN", "SPOKEN_RESPONSE_AR"]


# --------------------------------------------------------------------------
# Term lists
# --------------------------------------------------------------------------

_IMMEDIATE = [
    # English — unambiguous
    r"ambulanc\w*",
    r"paramedic\w*",
    r"\b999\b",
    r"\b998\b",
    r"\b997\b",  # UAE civil defence / fire
    r"electrocut\w+",
    r"unconscious",
    r"not\s+breathing",
    r"can'?t\s+breathe",
    r"bleeding",
    r"explosion",
    r"exploded",
    r"gas\s+leak",
    r"fatality",
    r"emergency\s+services",
    r"life\s+threatening",
    # Arabic — unambiguous
    r"إسعاف",       # ambulance
    r"نجدة",        # rescue / emergency help
    r"انفجار",      # explosion
    r"إصابة",       # injury
    r"مصاب",        # injured person
    r"اختناق",      # suffocation
]

# Fire is high-signal on a construction site, but has benign uses; handled via
# the exclusion list below rather than by demoting it to CONTEXTUAL.
_IMMEDIATE += [r"\bfire\b", r"حريق"]

_EXCLUSIONS = [
    r"fire\s+exit",
    r"fire\s+extinguisher",
    r"fire\s+alarm\s+(?:test|check|inspection|certificate)",
    r"fire\s+(?:safety\s+)?(?:certificate|drill|training|door|rating)",
    r"fire\s+fighting\s+(?:system|equipment|contract)",
    r"\bfired\b",
    r"civil\s+defence\s+(?:approval|noc|certificate|drawing)",
]

_CONTEXTUAL = [
    r"\bfell\b",
    r"\bfall(?:en|ing)?\b",
    r"collaps\w+",
    r"trapped",
    r"crush\w+",
    r"injur\w+",
    r"\bhurt\b",
    r"accident",
    r"\bemergency\b",
    r"burn(?:ed|ing|t)?\b",
    r"حادث",        # accident
    r"سقط",         # fell
    r"انهيار",      # collapse
]

_URGENCY = [
    r"\bworker\w*\b",
    r"\blabou?r(?:er)?s?\b",
    r"\bsomeone\b",
    r"\bsomebody\b",
    r"\bman\b",
    r"\bhospital\b",
    r"\bblood\b",
    r"\bhelp\b",
    r"\bscaffold\w*\b",
    r"\bcrane\b",
    r"\bheight\b",
    r"\bfloor\b",
    r"\blevel\b",
    r"\bsite\b",
    r"\bbadly\b",
    r"\bserious\w*\b",
    r"\bquick\w*\b",
    r"\bnow\b",
    r"عامل",        # worker
    r"مستشفى",      # hospital
    r"دم",          # blood
]


def _compile(patterns: list[str]) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE | re.UNICODE)


_RE_IMMEDIATE = _compile(_IMMEDIATE)
_RE_EXCLUSIONS = _compile(_EXCLUSIONS)
_RE_CONTEXTUAL = _compile(_CONTEXTUAL)
_RE_URGENCY = _compile(_URGENCY)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EmergencyCheck:
    triggered: bool
    tier: str | None = None  # "immediate" | "contextual"
    matched: tuple[str, ...] = ()

    def __bool__(self) -> bool:  # so `if check(text):` reads naturally
        return self.triggered


def _strip_excluded(text: str) -> str:
    """Blank out benign phrases so their keywords can't trigger a match."""
    return _RE_EXCLUSIONS.sub(" ", text)


def check(utterance: str) -> EmergencyCheck:
    """Test one utterance (partial or final STT result).

    Cheap enough to run on every partial transcript, which is the intent —
    we want to interrupt within a second or two, not at end of turn.
    """
    if not utterance or not utterance.strip():
        return EmergencyCheck(False)

    cleaned = _strip_excluded(utterance)

    if hits := _RE_IMMEDIATE.findall(cleaned):
        return EmergencyCheck(True, "immediate", tuple(_flatten(hits)))

    ctx = _RE_CONTEXTUAL.findall(cleaned)
    if ctx and _RE_URGENCY.search(cleaned):
        urg = _RE_URGENCY.findall(cleaned)
        return EmergencyCheck(True, "contextual", tuple(_flatten(ctx + urg)))

    return EmergencyCheck(False)


def _flatten(hits: list[object]) -> list[str]:
    """`findall` yields tuples when the pattern has groups; normalise."""
    out: list[str] = []
    for h in hits:
        if isinstance(h, tuple):
            out.extend(x for x in h if x)
        elif h:
            out.append(str(h))
    return out


# --------------------------------------------------------------------------
# What the agent says. Spoken immediately, before any transfer.
# --------------------------------------------------------------------------

SPOKEN_RESPONSE_EN = (
    "If this is an emergency, please hang up and call 999 now. "
    "I am putting you through to a member of our team."
)

# NOTE: have this reviewed by a native speaker before go-live.
SPOKEN_RESPONSE_AR = (
    "إذا كانت هذه حالة طارئة، الرجاء إنهاء المكالمة والاتصال على ٩٩٩ فوراً. "
    "سأقوم بتحويلك إلى أحد أعضاء فريقنا."
)
