// Play in the angle previews stops by itself after three rounds, where it began (design/sweep.mjs).
import assert from 'node:assert/strict';
import {mock} from 'node:test';
import {SWEEP_MS, SWEEP_ROUNDS, sweep} from '../discprobe/web/home/design/sweep.mjs';

mock.timers.enable({apis: ['setInterval']});
for (const [low, high, step, start] of [[0, 15, 1, 7], [0, 15, 1, 0], [0, 15, 1, 15], [0, 8, 1, 4], [-15, 15, 1.5, 0]]) {
  const seen = []; let view = start, stopped = 0;
  sweep({low, high, step, at: () => view, show: v => { seen.push(view = v); }, done: () => stopped++});
  const ticks = SWEEP_ROUNDS * 2 * (high - low) / step;
  mock.timers.tick(SWEEP_MS * (ticks - 1));
  assert.equal(stopped, 0, 'not before the last round ends');
  mock.timers.tick(SWEEP_MS * 100);
  assert.deepEqual([stopped, seen.length, view], [1, ticks, start]);
  assert.deepEqual([Math.min(...seen), Math.max(...seen)], [low, high]);
  assert.equal(seen.filter(v => v === high).length, SWEEP_ROUNDS);
}
// a view moved by hand goes on from there, stays in range and still stops; stopping by hand ends it without done()
let view = 3, stopped = 0, shown = 0;
const opts = {low: 0, high: 15, at: () => view, show: v => { view = v; shown++; assert.ok(v >= 0 && v <= 15); }, done: () => stopped++};
sweep(opts); mock.timers.tick(SWEEP_MS * 5); view = 14; mock.timers.tick(SWEEP_MS * 200); assert.equal(stopped, 1);
shown = 0; const timer = sweep(opts); mock.timers.tick(SWEEP_MS * 4); clearInterval(timer); mock.timers.tick(SWEEP_MS * 200);
assert.deepEqual([shown, stopped], [4, 1]);
console.log('PASS sweep');
