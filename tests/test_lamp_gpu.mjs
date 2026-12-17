import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {LampPreview, lampGpuEnabled, target} from '../discprobe/web/home/design/editor-lamp.mjs';
import {LampGpu, axisCells, opticsUniform, packCoverage, packMaterials, readExposure} from '../discprobe/web/home/design/lamp-gpu.mjs';
import {coverageFrom, loadTables, render} from '../discprobe/web/home/design/lamp-optics.mjs';
import {lampTone, pageTone, toneBytes} from '../discprobe/web/home/design/lamp-tone.mjs';

const dir = new URL('../discprobe/web/home/design/', import.meta.url);
const T = loadTables(JSON.parse(readFileSync(new URL('lamp-a3v3.json', dir), 'utf8')),
  Uint8Array.from(readFileSync(new URL('lamp-a3v3.bin', dir))).buffer);
const materials = [{id: 'dark', spec: 'a5a5'}, {id: 'random', spec: 'RND'},
  {id: 'stretched', spec: '0102030405', period_um: 1.3}];
const {packed, unknown} = packMaterials(T, materials);
assert.deepEqual(unknown, ['stretched']);
assert.deepEqual([...packed.slice(0, 4)], [T.index.get('A5') * T.dn * 3, 1, 1, 0]);
assert.equal(packed[4], -1);
assert.equal(packed[8], packed[0]);
assert.equal(packed[9], Math.fround(1.3 / T.c.A5_PERIOD_UM));
assert.deepEqual([...packCoverage({a: [0, 255], b: [2, 99], w: [128, 7]})], [0x800200, 0x0763ff]);
assert.deepEqual([...axisCells(8, 4)], [1, 1, 3, 3, 5, 5, 7, 7]);
assert.equal(readExposure(Float32Array.of(-1, 6, 0, 3, -1)), 5.88);
assert.equal(readExposure(Float32Array.of(-1, -1)), 1);

// Tracing visits every sample, even those outside the exposure and artwork.
// Skipping the flat regions must preserve the hole, rim and exact exposure.
{
  const cov = coverageFrom(Uint8Array.of(0, 1, 2, 0), null, 2, materials);
  const pose = {camera: [0, 75, 330], flash: [-43, 90, 330], rotate: 33};
  for (const opts of [{size: 127, k: 1}, {size: 113, k: 4, paper: true}, {size: 92, k: 3, edge: 59.5}]) {
    const full = render(T, cov, materials, pose, {...opts, traceDelta: true});
    const frame = render(T, cov, materials, pose, opts);
    assert.equal(frame.level, full.level);
    assert.deepEqual(frame.rgba, full.rgba);
  }
}

const pose = {camera: [0, 70, 330], flash: [-43.66, 89.79, 330], rotate: 90, delta_scale: .93};
const numbers = opticsUniform(T, 1024, 3, pose, {size: 792, k: 3, annulus: [24, 58]});
assert.deepEqual([...new Uint32Array(numbers.buffer, 0, 4)], [792, 3, 1024, 3]);
assert(Math.abs(numbers[12]) < 1e-15);
const reference = Math.max(...['A5', 'B9'].flatMap(spec =>
  Array.from({length: T.dn}, (_, i) => T.xyz[(T.index.get(spec) * T.dn + i) * 3 + 1])));
assert.deepEqual(numbers.slice(13, 20),
  Float32Array.of(1, .93, 120 / (792 * 3), 24, 58, T.c.TEX_GAIN / reference, 1 - T.c.DESATURATE));
assert.equal(numbers[23], T.xyz.length);

assert.equal(lampGpuEnabled({search: '?lampGpu=1'}), true);
assert.equal(lampGpuEnabled({search: '?lampGpu=0'}), false);
assert.equal(lampTone('studio'), null);
assert.equal(lampTone('constructor'), null);
assert.equal(lampTone('photo').power, 1);
assert.equal(pageTone(''), 'eye');
assert.equal(pageTone('?lampTone=unknown'), 'eye');
assert.equal(pageTone('?lampTone=photo'), 'photo');
assert.equal(lampTone(pageTone('?lampTone=none')), null);
assert.equal(lampTone(null), null);   // workers and the optics regression keep the model's own exposure
assert.deepEqual(toneBytes(1, 0), Uint8ClampedArray.from({length: 256}, (_, i) => i));
const eyeCurve = toneBytes(lampTone('eye').power, 0);
assert(eyeCurve[128] < 128 && eyeCurve[0] === 0 && eyeCurve[255] === 255);
assert.deepEqual(target(792, true, true), {size: 792, k: 1, n: 1024});
assert.equal(target(792, true, true).n, target(792, false).n);
await assert.rejects(LampGpu.create(T, {requestAdapter: async () => null}), /adapter unavailable/);
await assert.rejects(LampGpu.create(T, {requestAdapter: async () => { throw Error('init failed'); }}), /init failed/);

const sent = [], lines = [];
const lamp = new LampPreview({gpu: true, worker: () => ({postMessage: m => sent.push(m), terminate() {}}),
  bitmap: async image => image});
const view = (rev, angle) => lamp.view({rev, document: () => ({}), pose: {...pose, rotate: angle}, screen: 792});
const warn = console.warn;
console.warn = (...args) => lines.push(args);
try {
  view(1, 20);
  assert.equal(sent.at(-1).gpu, true);
  assert.equal(sent.at(-1).size, 792);
  view(1, 30);
  assert.equal(lamp.queued.pose.rotate, 30, 'latest pose waits for a drag frame');
  await lamp.message({type: 'gpu-fallback', error: 'device lost'});
  assert.equal(lamp.queued, null);
  view(1, 30);
  const request = sent.at(-1);
  assert.equal(request.gpu, undefined);
  assert.equal(request.size, 384);
  assert.equal(request.pose.rotate, 30);
  assert.equal(sent.filter(m => m.type === 'doc').length, 1);
  await lamp.message({...request, type: 'frame', image: {width: 384}, ms: 20});
  assert.equal(lamp.shown.image.width, 384);
  assert.equal(lamp.stats.at(-1).backend, 'cpu');
  await lamp.message({type: 'gpu-fallback', error: 'device lost'});
  assert.equal(lines.length, 1);
} finally {
  console.warn = warn;
  lamp.dispose();
}

console.log('lamp WebGPU: packed inputs, optics uniforms, exposure, full-size scheduling, missing adapter and device-loss fallback');
