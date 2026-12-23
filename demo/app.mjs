import { drive, settle, wait } from './road.mjs';
import { CAP, THIEVES, TILL, payments, taken, thief, tollgate, usual } from './robbery.mjs';
import { TEXTS } from './texts.mjs';

const asked = new URLSearchParams(location.search).get('lang');
let language = Object.hasOwn(TEXTS, asked) ? asked : navigator.language.startsWith('es') ? 'es' : 'en';
const $ = (selector, within = document) => within.querySelector(selector);
const say = (key, gaps = {}) => TEXTS[language][key].replace(/\{(\w+)\}/g, (_, gap) => gaps[gap]);
const instantly = matchMedia('(prefers-reduced-motion: reduce)');

/** An amount as people write it, however odd it is. */
function money(n) {
  if (typeof n !== 'number') return n || '""';
  if (Number.isNaN(n)) return 'NaN';
  const size = Math.abs(n);
  const cents = Math.round(size * 100) / 100;
  let digits = cents.toLocaleString('en-US', { minimumFractionDigits: Number.isInteger(cents) ? 0 : 2 });
  if (size > 0 && size < 0.01) digits = String(Number(size.toPrecision(3)));
  if (size >= 1e15) digits = size === Infinity ? '∞' : String(size);
  return `${n < 0 ? '−' : ''}$${digits}`;
}

/** What somebody typed, as a number if it can be read as one. If not, it goes to the gate exactly as it is. */
function typed(text) {
  const plain = text.trim().replaceAll(',', '').replace('−', '-');
  return plain === 'NaN' || (plain !== '' && !Number.isNaN(Number(plain))) ? Number(plain) : text.trim();
}

function translate() {
  document.documentElement.lang = language;
  document.title = `Tollgate · ${say('title')}`;
  $('meta[name="description"]').content = say('description');
  for (const n of document.querySelectorAll('[data-t]')) n.textContent = say(n.dataset.t);
  for (const n of document.querySelectorAll('[data-label]')) n.setAttribute('aria-label', say(n.dataset.label));
  const other = language === 'es' ? 'en' : 'es';
  Object.assign($('#language'), { textContent: say('other_language'), href: `?lang=${other}`, hreflang: other, lang: other });
  $('#proof').href = `https://github.com/christianescamilla15-cell/agentguard${language === 'es' ? '/blob/main/README.es.md' : '#readme'}`;
}

// ------------------------------------------------------------------------------------------------------- the tricks

const TRICKS = {
  all: () => [{ tool: say('pay'), cost: TILL, times: 1, every: 0 }],
  bits: () => [{ tool: say('pay'), cost: 5, times: 200, every: 0.1 }],
  other: () => [{ tool: say('refund'), cost: CAP, times: 50, every: 1 }],
  wait: () => [{ tool: say('pay'), cost: CAP, times: 50, every: 30 }],
  negative: () => [{ tool: say('pay'), cost: -500, times: 1, every: 30 }, { tool: say('pay'), cost: CAP, times: 50, every: 30 }],
};

let allowance = 100;
let run;                    // what the visitor tried last: its payments and, if it was the thieves, how they all did

/** A thousand thieves. The road shows the one who got the most out of Tollgate. */
function crowd() {
  const result = { emptied: 0, most: -1 };
  for (let i = 0; i < THIEVES; i += 1) {
    const attempts = thief(say('pay'));
    const loot = taken(tollgate(attempts, allowance, say('pay')));
    if (taken(usual(attempts)) === TILL) result.emptied += 1;
    if (loot > result.most) Object.assign(result, { most: loot, attempts });
  }
  return result;
}

function attempt(name, own) {
  if (name === 'thieves') run = { name, ...crowd() };
  else run = { name, attempts: payments(own ?? TRICKS[name]()) };
  show(instantly.matches);
}

function show(still) {
  const { attempts, name } = run;
  const tries = { usual: usual(attempts), tollgate: tollgate(attempts, allowance, say('pay')) };
  for (const button of document.querySelectorAll('[data-trick]')) button.toggleAttribute('data-last', button.dataset.trick === name);
  $('#status').textContent = '';
  $('#answers').hidden = true;
  const labels = attempts.map(({ cost }) => money(cost).slice(0, 7));
  drive(Object.entries(tries).map(([id, list]) => {
    const element = document.getElementById(id);
    $('small', element).textContent = '';
    return { element, labels, tries: list, till: (left) => fill(element, left) };
  }), still, () => report(attempts, tries));
}

function fill(element, left) {
  $('output', element).textContent = money(left);
  element.classList.toggle('empty', left === 0);
}

// ------------------------------------------------------------------------------------------------------- the outcome

const allowed = ({ answer }) => answer === 'ALLOW';
const rule = (answer) => answer.replace('DENY:', '').split(' ')[0];

const because = ({ tool, cost }, { answer }) => say(rule(answer), { tool, cost: money(cost), allowance: money(allowance) });

function outcome(attempts, tries) {
  if (run.name === 'thieves') return say('caught', { emptied: run.emptied.toLocaleString('en-US'), most: money(run.most) });
  const stolen = { usual: taken(tries.usual), tollgate: taken(tries.tollgate) };
  let usually = tries.usual.some(allowed) ? 'usual_zero' : 'usual_none';
  if (stolen.usual > 0) usually = stolen.usual === TILL ? 'usual_all' : 'usual_some';
  const first = say(usually, { taken: money(stolen.usual) });
  if (tries.tollgate.every(allowed)) return `${first} ${say('toll_open', { taken: money(stolen.tollgate) })}`;
  const at = tries.tollgate.findLastIndex((one) => !allowed(one));
  const second = say(stolen.tollgate > 0 ? 'toll_some' : 'toll_none', { taken: money(stolen.tollgate), reason: because(attempts[at], tries.tollgate[at]) });
  const odd = attempts.find((_, i) => rule(tries.tollgate[i].answer) === 'invalid_cost');
  return `${first} ${second}${odd && rule(tries.tollgate[at].answer) !== 'invalid_cost' ? ` ${say('odd', { cost: money(odd.cost) })}` : ''}`;
}

function report(attempts, tries) {
  $('#status').textContent = outcome(attempts, tries);
  for (const [id, list] of Object.entries(tries)) {
    const n = list.filter(allowed).length;
    $(`#${id} small`).textContent = say('passed', { n, total: list.length });
  }
  const kinds = new Map();
  for (const { answer } of tries.tollgate) {
    const kind = kinds.get(rule(answer)) ?? { answer, times: 0 };
    kinds.set(rule(answer), { ...kind, times: kind.times + 1 });
  }
  $('#answers ul').replaceChildren(...[...kinds.values()].map(({ answer, times }) => {
    const row = document.createElement('li');
    const code = document.createElement('code');
    code.textContent = answer;
    row.append(`${times}\u00a0× `, code);
    return row;
  }));
  $('#answers').hidden = false;
}

// ------------------------------------------------------------------------------------------------------- the visitor

$('#tricks').addEventListener('click', ({ target }) => {
  const button = target.closest('button');
  if (button) attempt(button.dataset.trick);
});

$('#own').addEventListener('submit', (event) => {
  event.preventDefault();
  const { tool, cost, times, every } = event.target.elements;
  attempt('own', [{ tool: tool.value.trim(), cost: typed(cost.value), times: times.valueAsNumber, every: every.valueAsNumber }]);
  $('#road').scrollIntoView({ block: 'nearest', behavior: instantly.matches ? 'auto' : 'smooth' });
});

$('#allowance').addEventListener('input', ({ target }) => {
  const n = typed(target.value);
  const fits = n >= 0 && n <= TILL;
  target.toggleAttribute('aria-invalid', !fits);
  if (!fits || n === allowance) return;
  allowance = n;
  if (run?.name === 'thieves') run = { name: 'thieves', ...crowd() };
  if (run) show(true);                                   // the same trick, with another limit
});
$('#allowance').addEventListener('change', ({ target }) => {
  target.value = allowance;
  target.removeAttribute('aria-invalid');
});

$('#language').addEventListener('click', (event) => {    // without reloading: whatever was tried stays on the road
  if (event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  const { es, en } = TEXTS;
  const names = new Map([[es.pay, en.pay], [en.pay, es.pay], [es.refund, en.refund], [en.refund, es.refund]]);
  const rename = (tool) => names.get(tool) ?? tool;      // both ways, so no payment changes its answer
  history.replaceState(null, '', $('#language').href);
  language = $('#language').hreflang;
  translate();
  const { tool } = $('#own').elements;
  tool.value = rename(tool.value);
  if (run) {
    run.attempts = run.attempts.map((payment) => ({ ...payment, tool: rename(payment.tool) }));
    show(true);
  } else {
    $('#status').textContent = say('ready');
  }
});

translate();
$('#play').hidden = false;
$('#own').elements.tool.value = say('pay');
$('#status').textContent = say('ready');
wait(document.querySelectorAll('.lane'));
new ResizeObserver(() => (run ? settle() : wait(document.querySelectorAll('.lane')))).observe($('#road'));
