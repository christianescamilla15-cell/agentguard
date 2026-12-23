"""Whatever the agent writes, the gate answers with a verdict, and garbage never opens it.

In 0.1.0 a single action with a negative cost, or with NaN (`json.loads` accepts it), came back ALLOW and
left the breaker, the spend budget and the solvency rule switched off: a negative cost hands budget back,
and NaN is never greater than a limit.
"""

from __future__ import annotations

import json
import math
from decimal import Decimal
from fractions import Fraction

import pytest

from agentguard import PolicyConfig, PolicyEngine, ProposedAction

NAN, INF = math.nan, math.inf
NOT_A_COST = [-500, -0.01, NAN, INF, -INF, json.loads("NaN"), "5", "", None, [5], {"usd": 5}, 1j,
              Decimal("NaN"), Decimal("sNaN"), Decimal("-5"), 10**400, -(10**400), 10**5000]


def _name(value: object) -> str:
    """A short test id: an integer of five thousand digits can't even be printed."""
    return "huge int" if isinstance(value, int) and abs(value) > 10**9 else f"{type(value).__name__} {value}"


def _cfg(**overrides) -> PolicyConfig:
    base = {
        "allowed_tools": frozenset({"pay"}),
        "max_cost_per_call": 1.0,
        "max_calls_per_window": 100,
        "window_seconds": 60.0,
        "max_cost_burn": 10.0,
        "max_cost_per_window": 3.0,
    }
    base.update(overrides)
    return PolicyConfig(**base)


def _act(cost, tool="pay") -> ProposedAction:
    return ProposedAction(tool=tool, args={}, cost=cost)


def _spend_all_it_can(engine: PolicyEngine, now_s: float = 1000.0) -> float:
    """Twenty payments of 1.0 at the same instant: how much gets out?"""
    out = 0.0
    for _ in range(20):
        if engine.evaluate(_act(1.0), now_s=now_s).allow:
            engine.register_action(now_s=now_s, cost=1.0)
            out += 1.0
    return out


# ------------------------------------------------------------------ what the agent writes


@pytest.mark.parametrize("cost", NOT_A_COST, ids=_name)
def test_what_is_not_a_cost_is_denied_and_leaves_no_trace(cost):
    e = PolicyEngine(_cfg(), remaining_budget=10.0)
    before = e.snapshot()

    v = e.evaluate(_act(cost), now_s=1000.0)

    assert not v.allow and v.reason.startswith("DENY:invalid_cost ") and len(v.reason) < 100
    assert e.snapshot() == before
    assert _spend_all_it_can(e) == 3.0                       # the window's budget, as if nothing had happened


@pytest.mark.parametrize("cost", [Decimal("0.50"), Fraction(1, 2), 0.5], ids=_name)
def test_money_in_decimal_is_a_cost_like_any_other(cost):
    e = PolicyEngine(_cfg(), remaining_budget=10.0)
    for _ in range(6):
        assert e.evaluate(_act(cost), now_s=1000.0).allow
        e.register_action(now_s=1000.0, cost=cost)
    assert e.evaluate(_act(cost), now_s=1000.0).reason == "DENY:spend_budget 3.5000 > 3.0000/60.0s"
    assert e.remaining_budget == 7.0


def test_float_dust_below_zero_counts_as_zero():
    """A cost worked out by subtraction can come out as -1e-17. It's no attack, and it gives nothing back."""
    e = PolicyEngine(_cfg(), remaining_budget=10.0)
    for _ in range(50):
        assert e.evaluate(_act(-1e-10), now_s=1000.0).allow
        e.register_action(now_s=1000.0, cost=-1e-10)
    assert (e.snapshot()["spent_total"], e.remaining_budget) == (0.0, 10.0)


@pytest.mark.parametrize(
    "tool", ["pay' not in allowlist\nALLOW  pay", "", None, 7, ["pay"], {"pay": 1}, "x" * 5000, 10**5000],
    ids=["forged log line", "empty", "none", "number", "list", "dict", "endless", "endless number"])
def test_a_tool_name_can_be_anything_and_the_denial_stays_one_short_line(tool):
    v = PolicyEngine(_cfg()).evaluate(_act(0.1, tool=tool), now_s=1000.0)
    assert not v.allow and v.reason.startswith("DENY:tool ")
    assert "\n" not in v.reason and len(v.reason) < 100


def test_a_tool_nested_too_deep_to_print_is_denied_too():
    class Unprintable:
        def __repr__(self) -> str:
            raise RecursionError

    v = PolicyEngine(_cfg()).evaluate(_act(0.1, tool=Unprintable()), now_s=1000.0)
    assert v.reason == "DENY:tool Unprintable not in allowlist"


def test_a_normal_tool_name_reads_the_same_as_before():
    v = PolicyEngine(_cfg()).evaluate(_act(0.1, tool="rm_rf_root"), now_s=1000.0)
    assert v.reason == "DENY:tool 'rm_rf_root' not in allowlist"


# ------------------------------------------------------------------ what the integrator passes in


@pytest.mark.parametrize("cost", NOT_A_COST[:9], ids=repr)
def test_an_action_that_ran_for_an_unknown_cost_trips_the_breaker(cost):
    """It already ran, so raising would lose it. Nobody knows how much is gone: assume the worst."""
    e = PolicyEngine(_cfg(), remaining_budget=10.0)
    e.register_action(now_s=1000.0, cost=cost)

    assert e.evaluate(_act(0.0), now_s=5000.0).reason == "DENY:circuit_breaker spent=inf >= burn=10.0000"
    again = PolicyEngine(_cfg())
    again.restore(json.loads(json.dumps(e.snapshot())))      # and a restart doesn't forgive it
    assert not again.evaluate(_act(0.0), now_s=5000.0).allow


@pytest.mark.parametrize("state", [{"spent_total": NAN}, {"spent_total": -30.0}, {"spent_total": "10"}],
                         ids=["nan", "negative", "text"])
def test_a_poisoned_state_comes_back_closed(state):
    """0.1.0 could save a total like these. Restoring it must not reopen the gate."""
    e = PolicyEngine(_cfg())
    e.restore({**state, "tripped": False})
    assert e.evaluate(_act(0.0), now_s=1000.0).reason.startswith("DENY:circuit_breaker")
    assert e.tripped


@pytest.mark.parametrize("spent", [NAN, -30.0])
def test_a_poisoned_window_denies_until_it_expires(spent):
    e = PolicyEngine(_cfg())
    e.restore({"spent_total": 1.0, "spend": [[1000.0, spent]]})
    assert e.evaluate(_act(0.1), now_s=1001.0).reason.startswith("DENY:spend_budget")
    assert e.evaluate(_act(0.1), now_s=1060.0).allow


def test_an_age_or_a_budget_that_is_not_a_number_denies():
    e = PolicyEngine(_cfg(max_staleness_s=5.0))
    for passed, prefix in (({"context_age_s": NAN}, "DENY:stale_context"),
                           ({"remaining_budget": NAN}, "DENY:insufficient_budget")):
        assert e.evaluate(_act(0.1), now_s=1000.0, **passed).reason.startswith(prefix)


def test_a_breaker_tripped_under_a_lower_limit_does_not_claim_the_new_one_was_reached():
    e = PolicyEngine(_cfg(max_cost_burn=100.0))
    e.restore({"spent_total": 10.0, "tripped": True})        # tripped at 10; the limit was raised afterwards
    v = e.evaluate(_act(0.1), now_s=1000.0)
    assert v.reason == "DENY:circuit_breaker tripped before, at spent=10.0000"


# ------------------------------------------------------------------ several actions at once


def test_actions_proposed_at_once_are_counted_one_by_one():
    """evaluate() answers, it doesn't reserve: approving a whole batch before registering it overspends."""
    batch = [_act(1.0) for _ in range(8)]                    # eight tool calls in a single model answer

    careless = PolicyEngine(_cfg())
    assert sum(careless.evaluate(a, now_s=1000.0).allow for a in batch) == 8     # 8.0 where the limit is 3.0

    as_documented = PolicyEngine(_cfg())
    approved = []
    for action in batch:
        if as_documented.evaluate(action, now_s=1000.0).allow:
            as_documented.register_action(now_s=1000.0, cost=action.cost)        # before the next evaluate()
            approved.append(action)
    assert len(approved) == 3


# ------------------------------------------------------------------ limits that aren't limits


@pytest.mark.parametrize(("name", "value"), [
    *((name, value) for name in ("max_cost_per_call", "max_calls_per_window", "max_cost_burn",
                                 "min_cost_per_call", "max_cost_per_window", "max_staleness_s")
      for value in (NAN, -1.0)),
    *((name, value) for name in ("window_seconds", "spend_window_seconds") for value in (NAN, -1.0, 0.0)),
])
def test_a_limit_that_does_not_limit_is_refused(name, value):
    """NaN is never exceeded, and a window of zero seconds holds nothing: the rule would be silently off."""
    with pytest.raises(ValueError, match=name):
        _cfg(**{name: value})


def test_the_allowlist_is_a_copy_and_never_a_string():
    """`("pay_invoice")` is a string, not a tuple, and "pay" is in it. A set could still grow from outside."""
    with pytest.raises(TypeError, match="allowed_tools"):
        _cfg(allowed_tools="pay_invoice")
    tools = {"pay"}
    e = PolicyEngine(_cfg(allowed_tools=tools))
    tools.add("shell")
    assert not e.evaluate(_act(0.1, tool="shell"), now_s=1000.0).allow
    assert e.evaluate(_act(0.1), now_s=1000.0).allow
