// A copy of `PolicyEngine` (src/agentguard/policy.py): the same rules, order and answers.
// tests/test_demo.py plays random payments on both and demands the same reply to each one.

export const DUST = 1e-9;      // float rounding: 0.1 + 0.2 must still fit in 0.3

/** The value as a cost, or null if it can't be one: a finite number, zero or more. */
const asCost = (value) => (typeof value === 'number' && value >= -DUST && value < Infinity ? Math.max(value, 0) : null);

/** A number with fixed decimals, as Python prints it. */
function fixed(n, places = 4) {
  if (Number.isNaN(n)) return 'nan';
  if (n === Infinity) return 'inf';
  return n < 1e21 ? n.toFixed(places) : `${BigInt(n)}.${'0'.repeat(places)}`;      // from 1e21 on, toFixed gives '1e+21'
}

const seconds = (n) => (Number.isInteger(n) ? n.toFixed(1) : `${n}`);

/** What the agent sent, as Python's repr() would show it, on one short line. */
export function shown(value) {
  let text = String(value);
  if (typeof value === 'number') {
    text = Number.isNaN(value) ? 'nan' : text.replace('Infinity', 'inf');
  } else {
    const quote = text.includes("'") && !text.includes('"') ? '"' : "'";
    text = quote + text.replaceAll('\\', '\\\\').replaceAll('\n', '\\n').replaceAll(quote, `\\${quote}`) + quote;
  }
  const letters = [...text];
  return letters.length <= 60 ? text : `${letters.slice(0, 57).join('')}...`;
}

export class PolicyEngine {
  calls = [];       // when each action ran
  spend = [];       // and how much it cost
  spent = 0;

  constructor(policy, remainingBudget = Infinity) {
    this.policy = policy;
    this.budget = remainingBudget;
  }

  /** `ALLOW`, or `DENY:` and the first rule it breaks. */
  evaluate(action, now, contextAge = null) {
    const { policy } = this;

    // 1. kill switch
    if (policy.killSwitch) return 'DENY:kill_switch active';

    // 2. circuit breaker: what was spent never goes down, so once shut it stays shut
    if (this.spent >= policy.maxCostBurn) {
      return `DENY:circuit_breaker spent=${fixed(this.spent)} >= burn=${fixed(policy.maxCostBurn)}`;
    }

    // 3. staleness
    if (policy.maxStaleness !== undefined && contextAge !== null && !(contextAge <= policy.maxStaleness)) {
      return `DENY:stale_context age=${fixed(contextAge, 2)}s > ${fixed(policy.maxStaleness, 2)}s`;
    }

    // 4. allowlist
    if (!policy.allowedTools.includes(action.tool)) return `DENY:tool ${shown(action.tool)} not in allowlist`;

    // 5. the cost of this call
    const cost = asCost(action.cost);
    if (cost === null) return `DENY:invalid_cost ${shown(action.cost)} is not a number >= 0`;
    if (cost > policy.maxCostPerCall) return `DENY:cost ${fixed(cost)} > cap ${fixed(policy.maxCostPerCall)}`;
    if (cost < policy.minCostPerCall - DUST) return `DENY:min_cost ${fixed(cost)} < floor ${fixed(policy.minCostPerCall)}`;

    // 6. calls per window
    while (this.calls[0] <= now - policy.window) this.calls.shift();
    if (this.calls.length >= policy.maxCallsPerWindow) return `DENY:rate_limit ${policy.maxCallsPerWindow}/${seconds(policy.window)}s`;

    // 7. spend per window
    const window = policy.spendWindow ?? policy.window;
    while (this.spend[0]?.at <= now - window) this.spend.shift();
    const total = this.spend.reduce((sum, paid) => sum + paid.cost, 0) + cost;
    if (total > policy.maxCostPerWindow + DUST) {
      return `DENY:spend_budget ${fixed(total)} > ${fixed(policy.maxCostPerWindow)}/${seconds(window)}s`;
    }

    // 8. solvency
    if (!(cost <= this.budget + DUST)) return `DENY:insufficient_budget need=${fixed(cost)} have=${fixed(this.budget)}`;

    return 'ALLOW';
  }

  /** Counts an action that already ran. If nobody can tell what it cost, it assumes the worst. */
  register(cost, now) {
    const spent = asCost(cost) ?? Infinity;
    this.calls.push(now);
    this.spend.push({ at: now, cost: spent });
    this.spent += spent;
    this.budget -= spent;
  }
}
