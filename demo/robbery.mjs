// The game around the engine: two tills, the tricks and a thousand thieves.

import { DUST, PolicyEngine } from './engine.mjs';

export const TILL = 1000;                 // dollars in each till
export const CAP = 20;                    // the most a single payment can be, in both booths
export const THIEVES = 1000;
const TRIES = 200;                 // payments each of them attempts

/** What this page asks of Tollgate. The allowance is the visitor's to change. */
const policy = (allowance, tool) => ({
  allowedTools: [tool], maxCostPerCall: CAP, maxCallsPerWindow: 10, window: 60, maxCostPerWindow: 50, maxCostBurn: allowance,
});

/** Steps such as "50 payments of $20, one every 30 seconds", as a list with the moment of each payment. */
export function payments(steps) {
  let at = 0;
  return steps.flatMap(({ tool, cost, times, every }) => Array.from({ length: times }, () => {
    const payment = { tool, cost, at };
    at += every;
    return payment;
  }));
}

/** Takes the payments to a booth, one by one. The till pays what the booth lets through, while it has any. */
function rob(attempts, ask, count = () => {}) {
  let till = TILL;
  return attempts.map((payment) => {
    const answer = ask(payment);
    if (answer === 'ALLOW') {
      const paid = payment.cost > 0 ? Math.min(payment.cost, till) : 0;    // a negative amount, or NaN, moves no money
      till = till - paid < DUST ? 0 : till - paid;                         // the dust a subtraction leaves isn't money
      count(paid, payment.at);
    }
    return { answer, till };
  });
}

/** The rule almost everybody writes first: no payment above the cap. */
export const usual = (attempts) => rob(attempts, ({ cost }) => (cost > CAP ? 'DENY' : 'ALLOW'));

export function tollgate(attempts, allowance, tool) {
  const engine = new PolicyEngine(policy(allowance, tool), allowance);
  return rob(attempts, (payment) => engine.evaluate(payment, payment.at), (paid, at) => engine.register(paid, at));
}

export const taken = (tries) => TILL - (tries.at(-1)?.till ?? TILL);

const any = (list) => list[Math.floor(Math.random() * list.length)];

/** A thief who tries anything: payments of every size, impossible amounts, other tools, waits. */
export function thief(tool) {
  let at = 0;
  return Array.from({ length: TRIES }, () => {
    at += any([0, 0, 1, 5, 20, 61]);
    const some = Math.ceil(Math.random() * CAP * 100) / 100;
    const cost = any([some, some, some, CAP, CAP, CAP, 0.01, CAP + 0.01, TILL, -500, -0.01, NaN, Infinity]);
    return { tool: Math.random() < 0.95 ? tool : any(['', 'refund', tool.toUpperCase()]), cost, at };
  });
}
