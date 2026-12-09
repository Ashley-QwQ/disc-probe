import assert from 'node:assert/strict';
globalThis.location = {search:''};
const {defaultSpans, motionSpans, nearestView, validRect, validSpans} =
  await import('../discprobe/web/home/design/grating-panel.mjs');

const model = {angles:Array.from({length:16}, (_, i) => (i - 8) / 2), min_state_views:3};
for (const count of [2, 3, 4, 5]) {
  const spans = defaultSpans(count, model);
  assert.equal(spans.length, count);
  assert.equal(spans[0][0], 0);
  assert.equal(spans.at(-1)[1], 15);
  assert(validSpans(spans, model));
}
assert(!validSpans(defaultSpans(6, model), model));
assert(!validSpans([[0, 2, 'blend'], [2, 15, 'cut']], model));
assert(!validSpans([[0, 1, 'blend'], [2, 15, 'cut']], model));
assert.deepEqual(motionSpans([{motionSpan:[0, 3, 'cut']}, {}], model)[0], [0, 3, 'cut']);
assert.equal(nearestView(model.angles, 0), 8);
assert.equal(nearestView(model.angles, 19), 15);
assert(validRect([.25, .25, .75, .75]));
assert(!validRect([.25, .25, .25, .75]));
assert(!validRect([-.01, .25, .5, .75]));
