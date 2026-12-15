// The saved view's text is encoded a slice at a time (flow-navigation.js): the bytes must be those of one Blob.
import assert from 'node:assert/strict';
import {textBlob} from '../discprobe/web/home/flow-navigation.js';

globalThis.document = {hidden: false};
for (const text of ['', 'abc', '新作品😀😀a😀', 'x😀'.repeat(50)]) for (const step of [2, 3, 7, 1 << 20]) {
  const blob = await textBlob(text, step);
  assert.equal(await blob.text(), text);
  assert.equal(blob.type, 'application/json');
}
// the page stays free between slices, and nothing waits once it is hidden
let turns = 0; const timer = setInterval(() => turns++, 0);
await textBlob('y'.repeat(40), 2); assert.ok(turns > 0, 'the page got a turn');
clearInterval(timer);
document.hidden = true;
let done = false; textBlob('z'.repeat(40), 2).then(() => { done = true; });
await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
assert.ok(done, 'a page going away is not made to wait');
console.log('PASS text blob');
