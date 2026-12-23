// Runs inside the page (tests/test_demo.py): clicks, types and returns what is on screen.
const one = (selector) => document.querySelector(selector);
const all = (selector, within = document) => [...within.querySelectorAll(selector)];
const words = (node) => node.textContent.replace(/\s+/g, ' ').trim();

function type(input, value, ...events) {
  input.value = value;
  for (const name of events) input.dispatchEvent(new Event(name, { bubbles: true }));
}

const DO = {
  trick: (name) => one(`[data-trick=${name}]`).click(),
  rush: (name) => one(`[data-trick=${name}]`).click(),          // and doesn't wait to see how it ends
  own: (fields) => {
    const form = one('#own');
    for (const [name, value] of Object.entries(fields)) type(form.elements[name], value);
    form.requestSubmit();
  },
  allowance: (value) => type(one('#allowance'), value, 'input'),
  leave: () => type(one('#allowance'), one('#allowance').value, 'change'),
  language: () => one('#language').click(),
};

const onScreen = () => ({
  language: document.documentElement.lang,
  query: location.search,
  status: words(one('#status')),
  tills: ['usual', 'tollgate'].map((id) => [words(one(`#${id} output`)), words(one(`#${id} small`))]),
  emptied: all('.lane').map((lane) => lane.classList.contains('empty')),
  answers: one('#answers').hidden ? [] : all('#answers li').map(words),
  selected: all('[data-last]').map((button) => button.dataset.trick),
  allowance: [one('#allowance').value, one('#allowance').hasAttribute('aria-invalid')],
  tool: one('#own').elements.tool.value,
  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
});

/** Each lane and the trucks left on it. */
const onTheRoad = () => all('.lane').map((lane) => [
  lane.className,
  all('.truck', lane).filter((truck) => truck.style.visibility !== 'hidden').map((truck) => [truck.textContent, truck.className, truck.style.transform]),
]);

async function landed() {
  for (let i = 0; i < 1000 && one('#status').textContent === ''; i += 1) await new Promise((go) => setTimeout(go, 20));
}

/** What the page looks like when it opens, and after each step. */
async function visitDemo(steps) {
  const screens = [onScreen()];
  for (const [step, value] of steps) {
    DO[step](value);
    if (step === 'rush') continue;
    await landed();
    screens.push(onScreen());
  }
  return {
    screens,
    road: onTheRoad(),
    texts: (await import('/texts.mjs')).TEXTS,
    translated: [...all('[data-t]').map((n) => [n.dataset.t, n.textContent]), ...all('[data-label]').map((n) => [n.dataset.label, n.ariaLabel])],
  };
}

/** The same actions the Python library gets, on the page's own copy of the engine. */
async function answerInThePage(runs) {
  const { PolicyEngine } = await import('/engine.mjs');
  return runs.map(({ policy, budget, actions }) => {
    const engine = new PolicyEngine(policy, budget);
    return actions.map(({ tool, cost, at, age, paid }) => {
      const answer = engine.evaluate({ tool, cost }, at, age);
      if (answer === 'ALLOW') engine.register(paid, at);
      return answer;
    });
  });
}

/** Some of the page's thieves and what each one got. Their amounts go as text: NaN doesn't travel as JSON. */
async function robInThePage(thieves, allowance) {
  const { taken, thief, tollgate } = await import('/robbery.mjs');
  return Array.from({ length: thieves }, () => {
    const attempts = thief('pay');
    const tries = tollgate(attempts, allowance, 'pay');
    return { attempts: attempts.map(({ tool, cost, at }) => [tool, String(cost), at]), answers: tries.map(({ answer }) => answer), taken: taken(tries) };
  });
}
