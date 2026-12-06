# VSBIC AI Call Assistant

Automated phone assistant for VSBIC International Contracting LLC — answers inbound
calls, qualifies the caller, books provisional site visits, and takes a structured
message.

**Design:** [ARCHITECTURE.md](ARCHITECTURE.md)

## Status

Phase 1 of 5. The **guardrail and rules layer** is built and tested. No telephony,
no model calls, no vendor accounts yet — that's deliberate: this layer is the part
that decides whether the system is safe, so it was built first and can be verified
offline.

```
vsbic/
  models.py      call envelope, categories, transfer roles
  config.py      hours, MOHRE midday ban, role→number routing (env-driven)
  emergency.py   Layer 0 — deterministic, pre-LLM emergency detection
  validator.py   Layer 3 — deterministic output guard (money, %, unsanctioned dates)
  knowledge.py   the approved knowledge base + a CI audit that keeps it clean
  tools.py       7 tool contracts, strict schemas, role-not-number transfers
  prompts.py     system prompt, consent announcement, fixed scripts
  escalation.py  the in-call escalation ladder, time-of-day aware
knowledge_base/
  vsbic.json     the ONLY material the agent may read aloud
tests/           74 tests, stdlib only
```

## Run the tests

```sh
uv run --with pytest python -m pytest
```

No API key, no phone line, no network.

## Configuration

Transfer destinations are resolved from the environment, never from anything a
caller says:

```sh
export VSBIC_TEL_DIRECTOR=+9715XXXXXXXX
export VSBIC_TEL_SITE_SUPERVISOR=+9715XXXXXXXX
export VSBIC_TEL_PROCUREMENT=+9715XXXXXXXX
export VSBIC_TEL_ACCOUNTS=+9715XXXXXXXX
export VSBIC_EMERGENCY_ALERT_NUMBERS=+9715XXXXXXXX,+9715XXXXXXXX
```

## Before this can go live

- [ ] **Arabic consent announcement** — `prompts.CONSENT_ANNOUNCEMENT_AR` is a
      placeholder. This sentence is what VSBIC's legal consent rests on under Penal
      Code Art. 431. It needs a professional translation, not a machine one.
- [ ] Native-speaker review of the other Arabic strings in `emergency.py`,
      `validator.py` and `prompts.py`.
- [ ] Verify the MOHRE midday-ban dates in `config.py` against the current
      ministerial resolution.
- [ ] Extend the emergency term lists in `emergency.py` after reviewing real calls.

## Next

Phase 2 — telephony and the live agent loop. Blocked on the du line and the
new-number-vs-port decision (ARCHITECTURE.md D1).
