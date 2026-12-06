"""Knowledge base, tool contracts, config and escalation rules."""

from __future__ import annotations

from datetime import datetime

from vsbic import knowledge, tools
from vsbic.config import TZ, TransferRouting, bookable, in_midday_ban, in_office_hours
from vsbic.escalation import Action, Trigger, decide
from vsbic.models import Category, TransferTarget

# --------------------------------------------------------------------------
# Knowledge base
# --------------------------------------------------------------------------


def test_knowledge_base_contains_nothing_sensitive() -> None:
    """CI guard: the failure mode is someone pasting a rate card in here later."""
    assert knowledge.audit() == {}, f"forbidden content in KB: {knowledge.audit()}"


def test_unknown_topic_returns_none_rather_than_guessing() -> None:
    assert knowledge.lookup("our_tender_prices") is None


def test_known_topic_resolves_in_both_languages() -> None:
    assert knowledge.lookup("office_hours", "en")
    assert knowledge.lookup("office_hours", "ar")


def test_missing_language_falls_back_to_english() -> None:
    assert knowledge.lookup("office_hours", "fr") == knowledge.lookup("office_hours", "en")


# --------------------------------------------------------------------------
# Tool contracts
# --------------------------------------------------------------------------


def test_every_tool_is_strict_and_closed() -> None:
    for tool in tools.TOOLS:
        assert tool["strict"] is True, tool["name"]
        schema = tool["input_schema"]
        assert schema["additionalProperties"] is False, tool["name"]
        assert set(schema["required"]) == set(schema["properties"]), tool["name"]


def test_transfer_destination_is_an_enum_not_free_text() -> None:
    """A caller-supplied number must not be dialable — this is toll-fraud defence."""
    dest = tools.TRANSFER_CALL["input_schema"]["properties"]["destination"]
    assert dest["enum"] == [str(t) for t in TransferTarget]
    assert "pattern" not in dest


def test_lookup_topics_track_the_knowledge_base() -> None:
    """The model can only ask for topics that exist — no probing."""
    assert tools.LOOKUP_INFO["input_schema"]["properties"]["topic"]["enum"] == list(
        knowledge.topics()
    )


def test_no_tool_can_read_prior_calls_or_send_messages() -> None:
    forbidden = {"send_email", "send_whatsapp", "lookup_client", "get_call_history", "dial"}
    assert forbidden.isdisjoint(tools.tool_names())


# --------------------------------------------------------------------------
# Config / working hours
# --------------------------------------------------------------------------


def test_office_hours() -> None:
    assert in_office_hours(datetime(2026, 8, 10, 10, 0, tzinfo=TZ))       # Monday 10:00
    assert not in_office_hours(datetime(2026, 8, 10, 3, 0, tzinfo=TZ))    # Monday 03:00
    assert not in_office_hours(datetime(2026, 8, 9, 10, 0, tzinfo=TZ))    # Sunday


def test_midday_work_ban_blocks_summer_afternoon_visits() -> None:
    in_season = datetime(2026, 8, 10, 13, 0, tzinfo=TZ)
    assert in_midday_ban(in_season)
    ok, reason = bookable(in_season)
    assert not ok and reason == "mohre_midday_ban"


def test_midday_ban_does_not_apply_out_of_season() -> None:
    assert not in_midday_ban(datetime(2026, 2, 10, 13, 0, tzinfo=TZ))


def test_normal_slot_is_bookable() -> None:
    ok, reason = bookable(datetime(2026, 8, 10, 9, 0, tzinfo=TZ))
    assert ok and reason is None


# --------------------------------------------------------------------------
# Escalation ladder
# --------------------------------------------------------------------------

ROUTING = TransferRouting(
    site_supervisor="+971500000001",
    procurement="+971500000002",
    accounts="+971500000003",
    director="+971500000004",
)

MIDNIGHT = datetime(2026, 8, 10, 2, 0, tzinfo=TZ)
WORKDAY = datetime(2026, 8, 10, 10, 0, tzinfo=TZ)


def test_emergency_bridges_at_any_hour() -> None:
    d = decide(Trigger.EMERGENCY, routing=ROUTING, now=MIDNIGHT)
    assert d.action is Action.BRIDGE_NOW
    assert d.target is TransferTarget.DIRECTOR
    assert d.speak_first and d.deliverable


def test_uncategorised_call_at_night_takes_a_message() -> None:
    """Nobody is woken at 02:00 because the bot was confused."""
    d = decide(Trigger.CANNOT_CLASSIFY, routing=ROUTING, now=MIDNIGHT)
    assert d.action is Action.TAKE_MESSAGE


def test_uncategorised_call_in_hours_transfers() -> None:
    d = decide(Trigger.CANNOT_CLASSIFY, routing=ROUTING, now=WORKDAY)
    assert d.action is Action.WARM_TRANSFER


def test_blocked_driver_reaches_the_site_supervisor_out_of_hours() -> None:
    """Time-critical categories ignore the clock."""
    d = decide(
        Trigger.TIME_CRITICAL_CATEGORY,
        category=Category.DELIVERY_DRIVER,
        routing=ROUTING,
        now=MIDNIGHT,
    )
    assert d.action is Action.WARM_TRANSFER
    assert d.target is TransferTarget.SITE_SUPERVISOR


def test_supplier_routes_to_procurement() -> None:
    d = decide(
        Trigger.CALLER_ASKED_FOR_HUMAN,
        category=Category.SUPPLIER_VENDOR,
        routing=ROUTING,
        now=WORKDAY,
    )
    assert d.target is TransferTarget.PROCUREMENT


def test_unconfigured_role_is_reported_not_crashed() -> None:
    d = decide(Trigger.CANNOT_CLASSIFY, routing=TransferRouting(), now=WORKDAY)
    assert not d.deliverable


def test_every_escalation_is_marked_for_review() -> None:
    for trigger in Trigger:
        assert decide(trigger, routing=ROUTING, now=WORKDAY).review
