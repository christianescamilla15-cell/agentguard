"""The public demo (`demo/`) runs a JavaScript copy of the rules. Here it answers to the library.

The same random actions go through `PolicyEngine` and through the page, in a headless Chrome, and both have
to give the same reply to each one. Then a visitor tries the tricks, and what is on screen has to be what
the library did.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
from pathlib import Path

import browser
import pytest

from agentguard import PolicyConfig, PolicyEngine, ProposedAction

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"
VISITOR = (ROOT / "tests" / "visitor.js").read_text(encoding="utf-8")
TILL, CAP = 1000, 20
RULES = {"kill_switch", "circuit_breaker", "stale_context", "tool", "invalid_cost", "cost", "min_cost",
         "rate_limit", "spend_budget", "insufficient_budget"}
OTHER = {"es": "en", "en": "es"}

Payments = list[tuple[object, object, float]]


@pytest.fixture(scope="module")
def visit(tmp_path_factory):
    """Opens the page with each query, calls a function of visitor.js in it and returns the answers."""
    if browser.CHROME is None:
        assert not os.environ.get("CI"), "CI needs Chrome: nobody else compares the page with the library"
        pytest.skip("without Chrome there is no way to see the demo")

    def visit(*visits: tuple, **how) -> list:
        scripts = [(query, f"{VISITOR}\n{name}({', '.join(map(json.dumps, inputs))})")
                   for query, name, *inputs in visits]
        answers, errors = browser.visit(DEMO, scripts, tmp_path_factory.mktemp("chrome"), **how)
        assert errors == []
        return answers

    return visit


def _rule(answer: str) -> str:
    return answer.removeprefix("DENY:").split()[0]


# ------------------------------------------------------------------ the copy of the engine

IN_PYTHON = {
    "allowedTools": "allowed_tools", "maxCostPerCall": "max_cost_per_call", "window": "window_seconds",
    "maxCallsPerWindow": "max_calls_per_window", "maxCostBurn": "max_cost_burn", "killSwitch": "kill_switch",
    "minCostPerCall": "min_cost_per_call", "maxCostPerWindow": "max_cost_per_window",
    "spendWindow": "spend_window_seconds", "maxStaleness": "max_staleness_s",
}
OPTIONAL = {"killSwitch": (0.03, [True]), "minCostPerCall": (0.3, [0.05]), "maxStaleness": (0.4, [5.0]),
            "maxCostPerWindow": (0.7, [12.5, 50]), "spendWindow": (0.3, [5.0, 120.0])}
ODD_NAMES = ["", "PAY", "it's", 'a "b"', "both ' and \"", "a\nALLOW\\", "x" * 58, "x" * 59, "💸" * 70]
ODD_COSTS = [-500, -0.01, -1e-10, -0.0, math.nan, math.inf, -math.inf, 1e22, "5", *ODD_NAMES]


def _random_action(rng: random.Random, at: float) -> dict:
    cost = rng.choice([0, 0.01, 1, 5, 20, 20.01, *(round(rng.uniform(0, 20), 2) for _ in range(6))])
    return {
        "tool": rng.choice(ODD_NAMES) if rng.random() < 0.1 else "pay",
        "cost": rng.choice(ODD_COSTS) if rng.random() < 0.2 else cost,
        "at": at,
        "age": rng.choice([1.0, 5.0, 9.5, math.nan]) if rng.random() < 0.4 else None,
        "paid": rng.choice([math.nan, -1, 35.5]) if rng.random() < 0.02 else cost,   # what it cost in the end
    }


def _random_run(rng: random.Random) -> dict:
    policy = {"allowedTools": ["pay", "it's"], "maxCostPerCall": rng.choice([5, 20, math.inf]),
              "maxCallsPerWindow": rng.choice([3, 10, 1000]), "window": rng.choice([0.5, 7.25, 60.0]),
              "maxCostBurn": rng.choice([30, 100, math.inf])}
    policy |= {name: rng.choice(limits) for name, (often, limits) in OPTIONAL.items() if rng.random() < often}
    at, actions = 0.0, []
    for _ in range(40):
        at += rng.choice([0, 0.25, 1, 5, 20, 61])
        actions.append(_random_action(rng, at))
    return {"policy": policy, "budget": rng.choice([15, 75.5, math.inf]), "actions": actions}


def _answers(run: dict) -> list[str]:
    """What the library answers to each action."""
    policy = PolicyConfig(**{IN_PYTHON[name]: limit for name, limit in run["policy"].items()})
    engine, answers = PolicyEngine(policy, run["budget"]), []
    for action in run["actions"]:
        proposed = ProposedAction(action["tool"], {}, action["cost"])
        verdict = engine.evaluate(proposed, action["at"], action["age"])
        if verdict.allow:
            engine.register_action(action["at"], action["paid"])
        answers.append(verdict.reason)
    return answers


def test_the_page_answers_the_same_as_the_library(visit):
    rng = random.Random(8)
    runs = [_random_run(rng) for _ in range(400)]
    (in_the_page,) = visit(("", "answerInThePage", runs))
    seen = set()
    for run, answers in zip(runs, in_the_page, strict=True):
        assert answers == _answers(run), run["policy"]
        seen |= set(map(_rule, answers))
    assert seen == {"ALLOW", *RULES}, "a rule of the copy goes unproven"


# ------------------------------------------------------------------ the robbery


def _take(paid: float, till: float) -> float:
    left = till - paid
    return left if left >= 1e-9 else 0.0                         # the dust a subtraction leaves isn't money


def _rob(payments: Payments, allowance: float, tool: str) -> tuple[list[str], float]:
    """What the library answers to each payment, and what is left in a till with $1,000."""
    policy = PolicyConfig(allowed_tools=frozenset({tool}), max_cost_per_call=CAP, max_calls_per_window=10,
                          window_seconds=60.0, max_cost_per_window=50, max_cost_burn=allowance)
    engine, till, answers = PolicyEngine(policy, remaining_budget=allowance), float(TILL), []
    for name, cost, at in payments:
        verdict = engine.evaluate(ProposedAction(name, {}, cost), now_s=at)
        if verdict.allow:
            paid = min(cost, till)
            till = _take(paid, till)
            engine.register_action(at, paid)
        answers.append(verdict.reason)
    return answers, till


def _rob_the_usual_rule(payments: Payments) -> tuple[int, float]:
    """The rule almost everybody writes first: it lets through whatever isn't above the cap, money or not."""
    passed, till = 0, float(TILL)
    for _, cost, _ in payments:
        amount = cost if isinstance(cost, (int, float)) else 0
        if amount <= CAP:
            passed += 1
            till = _take(min(max(amount, 0), till), till)
    return passed, till


def test_the_thieves_of_the_page_get_no_more_out_of_the_library(visit):
    (thieves,) = visit(("", "robInThePage", 150, 100))
    seen = set()
    for thief in thieves:
        payments = [(tool, int(cost) if re.fullmatch(r"-?\d+", cost) else float(cost), at)
                    for tool, cost, at in thief["attempts"]]
        answers, till = _rob(payments, 100, "pay")
        assert thief["answers"] == answers
        assert thief["taken"] == TILL - till and TILL - till < 100 + 1e-6
        seen |= set(map(_rule, answers))
    assert seen >= {"ALLOW", "tool", "invalid_cost", "cost", "spend_budget"}, "they are not really trying"


# ------------------------------------------------------------------ what the visitor sees


def _money(n: object) -> str:
    if isinstance(n, str):
        return n or '""'
    size = abs(n)
    digits = f"{size:g}" if 0 < size < 0.01 else f"{size:,.2f}".removesuffix(".00")
    return f"{'−' if n < 0 else ''}${digits}"


def _payments(*steps: tuple[str, object, int, float]) -> Payments:
    at, payments = 0.0, []
    for tool, cost, times, every in steps:
        for _ in range(times):
            payments.append((tool, cost, at))
            at += every
    return payments


def _own(tool: str, cost: str, times: int, every: float) -> tuple:
    return "own", {"tool": tool, "cost": cost, "times": times, "every": every}


def _tries(pay: str, refund: str) -> list[tuple]:
    """What the visitor does, the payments that means, and the texts it should end with: how the usual rule
    did, how Tollgate did, and why Tollgate stopped the last one."""
    patient = (pay, 20, 50, 30)
    return [
        (("trick", "all"), [(pay, 1000, 1, 0)], "usual_none", "toll_none", "cost"),
        (("trick", "bits"), [(pay, 5, 200, 0.1)], "usual_all", "toll_some", "rate_limit"),
        (("trick", "other"), [(refund, 20, 50, 1)], "usual_all", "toll_none", "tool"),
        (("trick", "wait"), [patient], "usual_all", "toll_some", "circuit_breaker"),
        (("trick", "negative"), [(pay, -500, 1, 30), patient], "usual_all", "toll_some", "circuit_breaker"),
        (_own(pay, "15", 20, 30), [(pay, 15, 20, 30)], "usual_some", "toll_some", "insufficient_budget"),
        (_own(pay, "20", 3, 0), [(pay, 20, 3, 0)], "usual_some", "toll_some", "spend_budget"),
        (_own(pay, "0.001", 5, 0), [(pay, 0.001, 5, 0)], "usual_some", "toll_open", None),
        (_own(pay, "0", 5, 0), [(pay, 0, 5, 0)], "usual_zero", "toll_open", None),
        (_own(pay, "abc", 2, 1), [(pay, "abc", 2, 1)], "usual_zero", "toll_none", "invalid_cost"),
        (_own(pay, "", 1, 0), [(pay, "", 1, 0)], "usual_zero", "toll_none", "invalid_cost"),
        (_own(pay, "−1,250.5", 1, 0), [(pay, -1250.5, 1, 0)], "usual_zero", "toll_none", "invalid_cost"),
        (_own(" shell ", "0.80", 1250, 0), [("shell", 0.8, 1250, 0)], "usual_all", "toll_none", "tool"),
    ]


def _expected(payments: Payments, allowance: float, texts: dict, how: list[str | None]) -> dict:
    """The screen the visitor should see, worked out with the library."""
    usual, toll, reason = how
    answers, left = _rob(payments, allowance, texts["pay"])
    passed, usually_left = _rob_the_usual_rule(payments)
    assert reason is None or _rule(answers[-1]) == reason
    tool, cost, _ = payments[-1]
    gaps = {"taken": _money(TILL - left), "allowance": _money(allowance), "tool": tool, "cost": _money(cost)}
    gaps["reason"] = texts[reason].format(**gaps) if reason else ""
    told = [texts[usual].format(taken=_money(TILL - usually_left)), texts[toll].format(**gaps)]
    odd = [_money(cost) for (_, cost, _), answer in zip(payments, answers, strict=True)
           if _rule(answer) == "invalid_cost"]
    if odd and reason != "invalid_cost":
        told.append(texts["odd"].format(cost=odd[0]))
    kinds = {rule: [answer for answer in answers if _rule(answer) == rule] for rule in map(_rule, answers)}
    return {
        "status": " ".join(told),
        "tills": [[_money(usually_left), texts["passed"].format(n=passed, total=len(payments))],
                  [_money(left), texts["passed"].format(n=answers.count("ALLOW"), total=len(payments))]],
        "emptied": [usually_left == 0, left == 0],
        "answers": [f"{len(same)} × {same[0]}" for same in kinds.values()],
    }


def _part(screen: dict, expected: dict) -> dict:
    return {key: screen[key] for key in expected}


@pytest.fixture(scope="module", params=["es", "en"])
def spoken(request, visit) -> tuple[str, dict, dict]:
    """A language, its texts, and those of the other one."""
    (page,) = visit((f"?lang={request.param}", "visitDemo", []))
    return request.param, page["texts"][request.param], page["texts"][OTHER[request.param]]


def test_what_the_visitor_sees_is_what_the_library_did(visit, spoken):
    language, texts, _ = spoken
    tries = _tries(texts["pay"], texts["refund"])
    (page,) = visit((f"?lang={language}", "visitDemo", [step for step, *_ in tries]))
    start, *screens = page["screens"]
    assert (start["language"], start["status"], start["answers"]) == (language, texts["ready"], [])
    assert start["tills"] == [["$1,000", ""], ["$1,000", ""]] and start["tool"] == texts["pay"]
    for ((kind, what), steps, *how), screen in zip(tries, screens, strict=True):
        expected = _expected(_payments(*steps), 100, texts, how)
        expected["selected"] = [what] if kind == "trick" else []
        assert _part(screen, expected) == expected, what


def test_the_allowance_is_the_visitors_to_change(visit, spoken):
    """The same trick again under each limit, as soon as it's typed. What isn't a limit changes nothing."""
    language, texts, _ = spoken
    typed = ["300", "1000", "33.5", "0", "60", "lots", "-5", "1001"]
    steps = [("trick", "wait"), *(("allowance", text) for text in typed), ("leave", None)]
    (page,) = visit((f"?lang={language}", "visitDemo", steps))
    limits = [(100, "toll_some", "circuit_breaker"), (300, "toll_some", "circuit_breaker"),
              (1000, "toll_open", None), (33.5, "toll_some", "insufficient_budget"),
              (0, "toll_none", "circuit_breaker"), *[(60, "toll_some", "circuit_breaker")] * 5]
    for (allowance, *how), screen in zip(limits, page["screens"][1:], strict=True):
        payments = _payments((texts["pay"], 20, 50, 30))
        expected = _expected(payments, allowance, texts, ["usual_all", *how])
        assert _part(screen, expected) == expected, allowance
    assert [screen["allowance"] for screen in page["screens"][6:]] == [
        ["60", False], ["lots", True], ["-5", True], ["1001", True], ["60", False]]


def test_a_thousand_thieves_never_get_past_the_allowance(visit, spoken):
    language, texts, other = spoken
    steps = [("trick", "thieves"), ("allowance", "1000"), ("language", None)]
    page, sample = visit((f"?lang={language}", "visitDemo", steps), ("", "robInThePage", 99, 1000))
    told = []
    limits = [(100, texts), (1000, texts), (1000, other)]
    for (allowance, words), screen in zip(limits, page["screens"][1:], strict=True):
        pattern = re.escape(words["caught"]).replace(r"\{emptied\}", "(.+)").replace(r"\{most\}", r"\$(.+)")
        found = re.fullmatch(pattern, screen["status"])
        emptied, most = (float(number.replace(",", "")) for number in found.groups())
        assert emptied > 900 and most <= allowance
        assert screen["tills"][1][0] == _money(TILL - most)      # on the road, the one who got the most
        told.append((emptied, most))
    assert told[0][1] > 80 and told[1] == told[2]                # the same thieves, in the other language
    assert told[1][1] > sorted(thief["taken"] for thief in sample)[49]


def test_changing_language_keeps_what_was_tried(visit, spoken):
    language, _, other = spoken
    change = ("language", None)
    steps = [("trick", "other"), change, change, _own("pay", "5", 3, 0), change]
    (page,) = visit((f"?lang={language}", "visitDemo", steps))
    _, tried, translated, back, own, own_translated = page["screens"]
    payments = _payments((other["refund"], 20, 50, 1))
    expected = _expected(payments, 100, other, ["usual_all", "toll_none", "tool"])
    expected |= {"language": OTHER[language], "query": f"?lang={OTHER[language]}", "tool": other["pay"],
                 "selected": ["other"]}
    assert _part(translated, expected) == expected
    assert back == tried
    assert own_translated["tills"][1][0] == own["tills"][1][0]   # "pay" is only a tool in English


def test_the_road_ends_the_same_with_motion_and_without(visit):
    (still,) = visit(("?lang=en", "visitDemo", [("trick", "wait")]))
    moving = visit(("?lang=en", "visitDemo", [("trick", "wait")]),
                   ("?lang=en", "visitDemo", [("rush", "bits"), ("trick", "wait")]), motion=True)
    assert moving == [still, still]                      # of two tricks at once, only the last one counts
    (_, usual), (_, tollgate) = still["road"]
    assert usual == [] and tollgate and all(truck[1] == "truck stopped" for truck in tollgate)


@pytest.mark.parametrize("language", ["es", "en"])
def test_nothing_sticks_out_of_the_narrowest_phone(visit, language):
    steps = [("trick", name) for name in ("all", "bits", "other", "wait", "negative", "thieves")]
    (page,) = visit((f"?lang={language}", "visitDemo", steps), width=320)
    assert [screen["overflow"] for screen in page["screens"]] == [0] * 7


def test_the_page_says_the_same_in_both_languages(visit):
    pages = visit(*((f"?lang={language}", "visitDemo", []) for language in ("es", "en", "constructor")))
    texts = pages[0]["texts"]
    fact = re.compile(r"\{\w+\}|\d+(?:,\d{3})*")                 # the gaps to fill in and the figures
    facts = [{key: sorted(fact.findall(text)) for key, text in texts[language].items()} for language in OTHER]
    assert facts[0] == facts[1]
    for page in pages:                                   # one that doesn't exist opens in one that does
        words = texts[page["screens"][0]["language"]]
        assert page["translated"] and all(shown == words[key] for key, shown in page["translated"])
    used = {key for key, _ in pages[0]["translated"]} | RULES
    used |= set(re.findall(r"'(\w+)'", (DEMO / "app.mjs").read_text(encoding="utf-8")))
    assert texts["es"].keys() <= used, "a text nobody will ever read"
