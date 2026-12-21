// The job clock on a fake clock: a page in the background, estimates far off, small wavers, zero, and clear().
import {test} from 'node:test';
import assert from 'node:assert/strict';

let now = 0, timers = [], ids = 0, seen;
const real = {set:globalThis.setTimeout, clear:globalThis.clearTimeout, performance:globalThis.performance};
const page = globalThis.document = {hidden:false, addEventListener(type, fn) { assert.equal(type, 'visibilitychange'); seen = fn; }};
const {countdown, countdownText} = await import('../discprobe/web/home/kit/countdown.mjs');

/** Runs `go(api)` with a fake clock; api.run moves time, with timers once a second, then once a minute when hidden. */
function fake(go) {
  now = 0; timers = []; page.hidden = false; seen = undefined;
  globalThis.performance = {now:() => now};
  globalThis.setTimeout = (fn, ms = 0) => { timers.push({id:++ids, fn, at:now + ms}); return ids; };
  globalThis.clearTimeout = id => { timers = timers.filter(t => t.id !== id); };
  const shown = [];
  let hiddenAt = 0;
  const clock = countdown(s => shown.push(s));
  const api = {
    clock, shown, last:() => shown.at(-1),
    hide() { page.hidden = true; hiddenAt = now; },
    show() { page.hidden = false; watched?.(); },
    run(to, estimate) {
      for (; now < to; now += 50) {
        const grid = !page.hidden ? 50 : now - hiddenAt < 300e3 ? 1000 : 60e3;
        if (estimate && now % 1000 === 0) clock.estimate(estimate(now));
        if (now % grid === 0) for (const t of timers.filter(t => t.at <= now)) { timers = timers.filter(x => x !== t); t.fn(); }
      }
    },
  };
  try { go(api); } finally {
    clock.clear();
    Object.assign(globalThis, {setTimeout:real.set, clearTimeout:real.clear, performance:real.performance});
  }
}
let watched;                    // the module listens once for the whole page
const left = total => t => (total - t) / 1000;

test('a watched 14-minute job shows every second once', () => fake(({clock, shown, run}) => {
  clock.estimate(840); watched ??= seen;
  assert.ok(watched, 'the page is watched');
  run(60e3, left(840e3));
  assert.deepEqual(shown, Array.from(shown, (_, i) => 840 - i));
  assert.ok(Math.abs(shown.at(-1) - 780) <= 1);
}));
test('back from the background: the right time at once, with no new estimate and no timer needed', () => fake(({run, hide, show, last}) => {
  run(180e3, left(840e3)); hide();
  run(720e3 - 50, left(840e3));
  assert.ok(Math.abs(last() - 120) <= 0.15 * 120 + 64, 'even a timer a minute keeps it near');
  now = 719e3; const before = timers.length;
  show();
  assert.equal(last(), 121);
  assert.equal(timers.length, before, 'one timer, started again');
  run(798e3, left(840e3));
  assert.ok(Math.abs(last() - 42) <= 1);
}));
test('a first estimate twice too long is put right at the next one', () => fake(({clock, run, last}) => {
  run(10e3, () => 1680);
  clock.estimate(830);
  assert.equal(last(), 830);
  run(60e3, left(840e3));
  assert.ok(Math.abs(last() - 780) <= 1);
}));
test('estimates that waver a little never make it jump or run backwards', () => fake(({shown, run}) => {
  run(820e3, t => Math.max(1, (840e3 - t) / 1000 * (1 + .08 * Math.sin(t / 7000))));
  for (let i = 1; i < shown.length; i++) assert.equal(shown[i - 1] - shown[i], 1, `${shown[i - 1]} -> ${shown[i]}`);
  assert.ok(Math.abs(shown.at(-1) - 20) <= 6, countdownText(shown.at(-1)));
}));
test('it starts again when the job goes on after zero', () => fake(({clock, run, last}) => {
  clock.estimate(2); run(4e3);
  assert.equal(last(), 0); assert.equal(timers.length, 0);
  clock.estimate(370);
  assert.equal(last(), 370);
  run(7.1e3); assert.equal(last(), 367);
}));
test('after clear nothing is shown again, whether a timer was due or the page comes back', () => fake(({clock, shown, run, hide, show}) => {
  clock.estimate(100); run(3e3); clock.clear();
  const count = shown.length;
  assert.equal(shown.at(-1), null);
  run(10e3); hide(); show(); run(20e3);
  assert.equal(shown.length, count); assert.equal(timers.length, 0);
  clock.estimate(50); run(22e3);
  assert.ok(shown.at(-1) <= 50, 'and it can be used again');
}));
