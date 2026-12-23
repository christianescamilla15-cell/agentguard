"""Shared types — kept dependency-free on purpose.

agentguard works with PROPOSED actions, not executed ones. The agent (the LLM
or strategy) produces a ProposedAction; the PolicyEngine returns a Verdict. If
ALLOW, the executor runs it. The policy never trusts the agent.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ProposedAction:
    """An action the agent wants to take. Fully untrusted.

    Attributes:
        tool: identifier of the tool / action (must be in the allowlist).
        args: opaque payload — not inspected by the policy engine.
            Validate inside the tool implementation if needed.
        cost: estimated cost of running this action, in caller-defined units
            (USD, tokens, calls, etc.). The same unit is used for caps and
            budgets in PolicyConfig. Work it out from `args` yourself: the
            policy denies what isn't a number >= 0, but it can't tell that an
            agent asked for 500 and declared 5.
        actor: optional identifier of who/what is proposing (agent name,
            tenant id, session id). Useful for per-actor scoping in the
            future; not yet enforced.
    """

    tool: str
    args: dict[str, Any]
    cost: float | Decimal
    actor: str = ""


@dataclass(frozen=True)
class Verdict:
    """Decision returned by PolicyEngine.evaluate()."""

    allow: bool
    reason: str  # human-readable; includes a stable DENY:<rule> prefix on denies
