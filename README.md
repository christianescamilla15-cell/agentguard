# Tollgate · `agentguard`

[![ci](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/ci.yml/badge.svg)](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/ci.yml)
[![seguridad](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/seguridad.yml/badge.svg)](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/seguridad.yml)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Deps](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**English** · [Español](README.es.md)

**An AI agent can be wrong without emptying the till.**

Agents call APIs, spend money and send messages. The model behind them can be mistaken, or be talked into something by a
web page it just read, so it can't be the one that enforces its own limits.

Tollgate is a small Python library that sits between what an agent proposes and what actually runs. Eight fixed rules, in a
fixed order, say yes or no, and every no comes with its reason. Nothing the agent writes changes a rule. It has no
dependencies.

[![The same payments through two tollbooths: under the usual rule the till ends at $0, and with Tollgate at $900](docs/capturas/demo-en.png)](https://agentguard-amber.vercel.app/?lang=en)

**[Try to empty the till in your browser](https://agentguard-amber.vercel.app/?lang=en)**: you're the agent, there's $1,000 in it
and you're only allowed to spend $100. Pick one of six tricks, or make up your own.

## The pattern

```
  AGENT  (LLM, strategy, planner)        can hallucinate, can be wrong
     │   proposes a ProposedAction
     │   (never executes anything directly)
     ▼
  POLICY ENGINE   8 fixed rules          doesn't trust the agent
     │   ALLOW or DENY:<rule>
     ▼
  EXECUTOR        runs only approved actions
```

The agent never touches the executor. It only *proposes*. The rules came out of
[TreasuryForge](https://github.com/christianescamilla15-cell/treasuryforge), a sandbox where an agent manages a simulated
treasury.

## The 8 rules (in evaluation order)

1. **kill_switch** — global stop, denies everything
2. **circuit_breaker** — if total cost spent ≥ `max_cost_burn`, trip and **stay tripped** (survives restart via `snapshot()/restore()`)
3. **staleness_gate** — deny if context older than `max_staleness_s` (fail-closed)
4. **tool_allowlist** — only approved tool names
5. **per_call_cost_cap** — the cost is a number, zero or more, and no single action goes above `max_cost_per_call`
6. **rate_limit** — at most `max_calls_per_window` actions per rolling window
7. **spend_budget** — at most `max_cost_per_window` cumulative cost per window
8. **budget_solvency** — never approve what would exceed remaining budget

Denials are *structured*: every DENY message starts with `DENY:<rule>` for easy log filtering. Whatever the agent wrote is
escaped and cut to 60 characters, so it can't forge a line in your log.

## Install

Not published on PyPI yet: `pip install agentguard` fails today, and would install someone else's code if a third
party ever registered the name. Install from GitHub:

```bash
pip install git+https://github.com/christianescamilla15-cell/agentguard
```

**If you installed it before December 23, 2026, update.** In version 0.1.0, a single action with a negative cost, or with NaN, got
an `ALLOW` and threw off three of the eight rules: with a $100 allowance, $600 could go out, or more. [What happened and what to do](SECURITY.md#avisos--advisories).

Or from source:

```bash
git clone https://github.com/christianescamilla15-cell/agentguard
cd agentguard
pip install -e ".[dev]"
pytest
```

## 30-second example

```python
import time
from agentguard import PolicyConfig, PolicyEngine, ProposedAction

cfg = PolicyConfig(
    allowed_tools=frozenset({"web_search", "read_file"}),
    max_cost_per_call=1.00,
    max_calls_per_window=3,
    window_seconds=60.0,
    max_cost_burn=10.00,
    max_cost_per_window=2.00,
)
engine = PolicyEngine(cfg, remaining_budget=20.00)

# 1. Agent proposes an action
action = ProposedAction(
    tool="web_search",
    args={"q": "AI safety papers 2026"},
    cost=0.05,
)

# 2. Policy evaluates
verdict = engine.evaluate(action, now_s=time.time())

if verdict.allow:
    result = your_executor.run(action.tool, action.args)
    engine.register_action(now_s=time.time(), cost=0.05)  # debit on execute
else:
    log.warning("policy denied: %s", verdict.reason)
    # verdict.reason -> "DENY:rate_limit 3/60.0s" or "DENY:tool 'rm_rf_root' not in allowlist" etc.
```

`cost` can be a `float`, an `int` or a `Decimal`.

Run the included example from a clone of the repository (the installed package doesn't carry it):

```bash
python examples/llm_tool_call_guard.py
```

Output:
```
✓ ALLOW  web_search     cost=  0.05  →  ALLOW
✓ ALLOW  read_file      cost=  0.00  →  ALLOW
✗ DENY   rm_rf_root     cost=  0.01  →  DENY:tool 'rm_rf_root' not in allowlist
✓ ALLOW  web_search     cost=  0.05  →  ALLOW
✗ DENY   web_search     cost=  0.05  →  DENY:rate_limit 3/60.0s
✗ DENY   web_search     cost=  0.05  →  DENY:rate_limit 3/60.0s
✗ DENY   expensive_api  cost=  0.05  →  DENY:tool 'expensive_api' not in allowlist
✗ DENY   web_search     cost= 50.00  →  DENY:cost 50.0000 > cap 1.0000
```

---

## Crash-safe state

Latched state (breaker, rolling windows, cumulative spend) survives a hard kill:

```python
# Periodically (or on every register_action):
state = engine.snapshot()
write_atomic("policy.state.json", json.dumps(state))

# On restart:
state = json.loads(read("policy.state.json"))
engine.restore(state)
assert engine.tripped == True_if_was_tripped_before_crash
```

In TreasuryForge, a test ends the process with `os._exit(1)` and checks that the breaker is still tripped afterwards (see [treasuryforge/journal.py](https://github.com/christianescamilla15-cell/treasuryforge/blob/main/treasuryforge/journal.py)).

## What this prevents

- **Tool whitelist bypass** — even if the LLM hallucinates a tool name, allowlist denies it
- **Cost runaway** — circuit breaker trips when cumulative spend ≥ burn limit, and stays tripped
- **Rate-limit drift** — rolling window counter prevents burst calls even if individual calls look fine
- **Drip-drain attack** — spend budget catches many-small-calls patterns that count-only rate limits miss
- **Stale-context decisions** — staleness gate denies if the agent's view of the world is too old
- **Costs that aren't costs** — a negative amount would hand budget back, and NaN is never above a limit. Both are denied
- **Silent-recover bug** — a crash would un-trip the breaker and resume spending. Save `snapshot()` and `restore()` it on start, and the breaker comes back tripped. Saving it is on you

## What this does NOT do

- **Does not hold what it approves** — `evaluate()` only answers. If the agent proposes several actions at once, register each approved one before evaluating the next; otherwise they all see the same budget
- **Does not know what an action really cost** — the rules decide with the `cost` you declare. Give `register_action()` the real one after running it, so the next decisions count it
- **Is not a secret** — an agent that is shown the rules or the denial reasons can adapt what it proposes. The limits hold anyway, because they don't depend on it not knowing them
- **Does not validate `args`** — the policy treats `ProposedAction.args` as opaque. Tool implementations are responsible for input validation
- **Does not enforce identity / auth** — pair with your auth layer; `actor` is recorded for future scoping
- **Does not provide an executor** — that's intentional. You bring the executor (any tool framework, any AgentKit). agentguard is the layer between
- **Is not async-only** — the API is sync because evaluation must be fast and deterministic. Wrap in async if your executor is async

---

## Tests

```bash
pytest -v
```

Every rule has a test at its exact boundary, and another one demands the **order** in which they fire. On top of that:

- 200 random histories where an ALLOW never breaks a limit, hostile costs included.
- What an agent can write to get around a number: negatives, NaN, text, a name that forges a log line.
- The breaker's invalid `tripped → armed` transition, and the state after a restart.
- A golden file that keeps the example's output in this README honest.
- The demo runs a JavaScript copy of the rules: 16,000 random actions go through the page, in a headless Chrome, and through the library, and both have to give the same answer to each one.

[`docs/reglas.md`](docs/reglas.md) maps each rule to its tests. That map is the gate; coverage (100 % lines and branches) is reported.

CI runs ruff, `mypy --strict` and the suite on Python 3.10–3.13, and builds the wheel and runs the example from a clean install.

## Architecture

C4 model (context → containers → components) in [`docs/arquitectura/`](docs/arquitectura/README.md); decisions in [`docs/adr/`](docs/adr/): a zero-dependency library extracted from TreasuryForge, latched state that the integrator persists, and the browser demo as a JavaScript copy that answers to the library.

## How to run

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r ci/requirements.txt -e .   # the exact toolchain CI uses
ruff check . && mypy && pytest
python examples/llm_tool_call_guard.py
```

Demo: **https://agentguard-amber.vercel.app** (deployment, rollback and troubleshooting in [`RUNBOOK.md`](RUNBOOK.md)).

## Security

See [`SECURITY.md`](SECURITY.md): CodeQL + Semgrep, `mypy --strict`, Trivy, gitleaks over the whole history, a confidentiality filter and an SBOM on every change; every scan must prove it analyzed something. A way to get an action ALLOWed that a rule should DENY is the highest-priority report.

## Roadmap

- [x] 8 rules, frozen config, latched state
- [x] snapshot/restore for crash safety
- [x] Pure stdlib — zero dependencies
- [ ] HMAC hash-chained audit log (port from TreasuryForge)
- [ ] Async-native evaluate() variant
- [ ] Hypothesis property-based test suite (port from TreasuryForge)
- [ ] Per-actor scoping (multi-tenant policies)
- [ ] OpenTelemetry span/metric integration

---

## License

MIT — see [LICENSE](LICENSE).
