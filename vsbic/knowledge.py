"""The knowledge base — the only material the agent may read out.

Read-only from the agent's point of view. Contrast with the call database,
which is write-only. See ARCHITECTURE.md §7, Layer 1.

The `lookup_info` tool takes an **enum of topic keys generated from this file**,
not free text. That means the model cannot probe for information that isn't
here: an unknown topic isn't a failed search, it's an invalid tool call.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

__all__ = ["topics", "lookup", "audit", "KB_PATH"]

KB_PATH = Path(__file__).resolve().parent.parent / "knowledge_base" / "vsbic.json"

_RESERVED = {"_README"}


@lru_cache(maxsize=1)
def _load() -> dict[str, dict[str, str]]:
    with KB_PATH.open(encoding="utf-8") as fh:
        raw = json.load(fh)
    return {k: v for k, v in raw.items() if k not in _RESERVED}


def topics() -> tuple[str, ...]:
    """Topic keys, in file order. These become the tool's enum."""
    return tuple(_load())


def lookup(topic: str, language: str = "en") -> str | None:
    """Return the approved wording for `topic`, or None if it doesn't exist.

    None is a normal outcome, not an error: the agent's response to it is the
    safe fallback, which is exactly the behaviour we want for anything the
    knowledge base doesn't cover.
    """
    entry = _load().get(topic)
    if entry is None:
        return None
    return entry.get(language) or entry.get("en")


# --------------------------------------------------------------------------
# Admission test — run in CI so the KB cannot silently acquire a price
# --------------------------------------------------------------------------

_FORBIDDEN = {
    "currency_amount": re.compile(
        r"(?:aed|dhs?|dirhams?|درهم)\s*[\d,.]+|[\d,.]+\s*(?:aed|dhs?|dirhams?|درهم)",
        re.IGNORECASE | re.UNICODE,
    ),
    "scaled_number": re.compile(
        r"\b\d[\d,.]*\s*(?:k|thousand|million|lakh|crore)\b", re.IGNORECASE
    ),
    "percentage": re.compile(r"\d+\s*(?:%|percent)", re.IGNORECASE),
    "phone_number": re.compile(r"\+?\d[\d\s\-()]{7,}"),
    "email_address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
}


def audit() -> dict[str, list[str]]:
    """Scan the knowledge base for content that must never be in it.

    Returns a mapping of topic -> list of violations. Empty means clean.
    Wire this into CI: the failure mode this guards against is someone
    helpfully pasting a rate card into the KB months from now.
    """
    problems: dict[str, list[str]] = {}
    for topic, entry in _load().items():
        for lang, text in entry.items():
            for label, pattern in _FORBIDDEN.items():
                if pattern.search(text):
                    problems.setdefault(topic, []).append(f"{lang}: {label}")
    return problems
