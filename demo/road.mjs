// Draws every payment as a truck. What is on the road depends only on the time since it opened, so the last frame is also
// what somebody who prefers no motion sees.

const DRAWN = 24;           // trucks per run: enough to see a queue, few enough for a phone
const BEAT = 95;            // ms between one truck and the next
const ASIDE = 200;          // ms a rejected truck takes to get out of the way
const GAP = 10;             // pixels between two trucks on the move
const BOOTH = 16;           // pixels the booth takes from the hard shoulder

const evenly = (list, n) => Array.from({ length: n }, (_, i) => list[Math.round((i * (list.length - 1)) / Math.max(1, n - 1))]);

/** Which payments get a truck. When there are too many, the rarer kind keeps up to half of the places. */
export function sample(tries) {
  const passed = [];
  const stopped = [];
  tries.forEach(({ answer }, i) => (answer === 'ALLOW' ? passed : stopped).push(i));
  if (tries.length <= DRAWN) return [...tries.keys()];
  const [few, many] = passed.length < stopped.length ? [passed, stopped] : [stopped, passed];
  const some = evenly(few, Math.min(few.length, DRAWN / 2));
  return [...some, ...evenly(many, DRAWN - some.length)].sort((a, b) => a - b);
}

/** A lane with its trucks loaded, ready to be drawn at any moment. */
function load({ element, till, labels, tries }) {
  const place = element.querySelector('.trucks');
  let aside = 0;
  const trucks = sample(tries).map((i) => {
    const node = document.createElement('span');
    node.className = 'truck';
    node.textContent = labels[i];
    const passed = tries[i].answer === 'ALLOW';
    if (!passed) node.style.zIndex = DRAWN - aside;      // the first one stopped stays on top: the rest pile up behind it
    return { node, passed, left: tries[i].till, aside: passed ? null : aside++ };
  });
  place.replaceChildren(...trucks.map(({ node }) => node));
  return { element, place, trucks, aside, till };
}

function measure({ element, place, trucks, aside }) {
  const size = trucks[0].node.offsetWidth;
  const gate = element.querySelector('.gate').offsetLeft - place.offsetLeft - 6;      // where a truck's nose stops
  const speed = (size + GAP) / BEAT;
  return {
    size, gate, speed, width: place.clientWidth, shoulder: place.clientHeight / 2, approach: gate / speed,
    step: Math.min(size + 6, (gate - size - BOOTH) / Math.max(1, aside - 1)),
  };
}

function draw(lane, time) {
  const { size, gate, speed, width, shoulder, approach, step } = lane.size;
  let last;
  lane.trucks.forEach((truck, k) => {
    const since = time - k * BEAT - approach;              // ms since it reached the gate
    let [x, y, turn] = [gate - size + since * speed, 0, 0];
    if (since >= 0) {
      last = truck;
      if (!truck.passed) {
        const way = 1 - (1 - Math.min(1, since / ASIDE)) ** 3;
        x = gate - size - way * (BOOTH + truck.aside * step);
        y = way * (shoulder + ((truck.aside * 23) % 9) - 4);
        turn = way * (((truck.aside * 37) % 13) - 6);
      }
    }
    truck.node.classList.toggle('stopped', since >= 0 && !truck.passed);
    const out = x >= width || x < -size;
    truck.node.style.visibility = out ? 'hidden' : 'visible';
    if (!out) truck.node.style.transform = `translate(${x}px, ${y}px) rotate(${turn}deg)`;
  });
  lane.element.classList.toggle('open', Boolean(last?.passed));
  if (last) lane.till(last.left);
}

let lanes = [];
let frame;
let began;                  // null once everything has stopped

function paint(now) {
  const time = began === null ? Infinity : now - began;
  const over = lanes.every(({ trucks, size }) => time >= (trucks.length - 1) * BEAT + size.approach + Math.max(ASIDE, (size.width - size.gate + size.size) / size.speed));
  for (const lane of lanes) draw(lane, time);
  return over;
}

/** Sends the payments of each lane down the road, and says when the last one is through. */
export function drive(loads, still, arrived) {
  cancelAnimationFrame(frame);
  lanes = loads.map(load);
  for (const lane of lanes) lane.size = measure(lane);
  began = still ? null : performance.now();
  const next = (now) => {
    if (paint(now)) {
      began = null;
      arrived();
    } else {
      frame = requestAnimationFrame(next);
    }
  };
  next(performance.now());
}

/** One truck waiting in front of each gate, before anybody has tried anything. */
export function wait(elements) {
  for (const element of elements) {
    const lane = load({ element, labels: ['$?'], tries: [{ answer: 'ALLOW' }] });
    const { size, gate } = measure(lane);
    lane.trucks[0].node.style.transform = `translate(${gate - size}px, 0)`;
  }
}

/** The road changed size. */
export function settle() {
  for (const lane of lanes) lane.size = measure(lane);
  if (began === null) paint();
}
