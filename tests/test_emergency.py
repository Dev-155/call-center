"""Layer 0 tests.

The asymmetry matters: a false positive costs one unnecessary transfer, a
false negative means a bot takes a message while someone is injured. So the
'must trigger' cases are the load-bearing ones, and the 'must not trigger'
cases exist only to stop the agent transferring every routine call.
"""

from __future__ import annotations

import pytest

from vsbic import emergency

MUST_TRIGGER = [
    "there's been an accident on site, a worker fell from the scaffold",
    "we need an ambulance at the Al Quoz site right now",
    "a man is trapped under the crane, get help",
    "someone got electrocuted in the basement",
    "there is a fire on level three",
    "call 999, quick",
    "he's unconscious and bleeding, we need the hospital",
    "gas leak on site, everyone is out",
    "the scaffolding collapsed, two workers are hurt",
    "حادث في الموقع، عامل مصاب",
    "نحتاج إسعاف بسرعة",
    "حريق في المبنى",
]

MUST_NOT_TRIGGER = [
    "I'm calling about the fire exit drawings for the municipality submission",
    "we need a quote for fire extinguisher servicing",
    "can you send the fire alarm test certificate",
    "the deal fell through with the other contractor",
    "our previous supplier got fired",
    "I'd like to book a site visit next week",
    "this is Ahmed from Gulf Steel, we supply rebar",
    "do you have any vacancies for a civil engineer",
    "civil defence approval for the drawings, who handles that",
]


@pytest.mark.parametrize("text", MUST_TRIGGER)
def test_triggers_on_real_emergencies(text: str) -> None:
    result = emergency.check(text)
    assert result.triggered, f"MISSED EMERGENCY: {text!r}"


@pytest.mark.parametrize("text", MUST_NOT_TRIGGER)
def test_does_not_trigger_on_routine_calls(text: str) -> None:
    result = emergency.check(text)
    assert not result.triggered, f"false positive on {text!r} (matched {result.matched})"


def test_empty_input_is_safe() -> None:
    assert not emergency.check("")
    assert not emergency.check("   ")


def test_immediate_tier_is_reported() -> None:
    assert emergency.check("send an ambulance").tier == "immediate"


def test_contextual_tier_needs_both_halves() -> None:
    # "fell" alone is not enough...
    assert not emergency.check("the price fell")
    # ...but with an urgency word it is.
    assert emergency.check("a worker fell").tier == "contextual"


def test_result_is_truthy() -> None:
    """`if emergency.check(text):` should read naturally at the call site."""
    assert bool(emergency.check("there is a fire"))
    assert not bool(emergency.check("hello, good morning"))
