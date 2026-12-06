"""VSBIC AI call assistant — guardrail and rules layer.

Nothing in this package talks to a phone line, a model, or a vendor. It is the
deterministic core: emergency detection, output validation, tool contracts,
escalation rules and the approved knowledge base. All of it is testable
offline, which is why it was built first.

See ARCHITECTURE.md for the design it implements.
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
