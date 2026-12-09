// Run with chrome-headless-shell. --baseline measures both existing CPU preview paths.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as delay } from 'node:timers/promises';
import { launchBrowser, removeProfile, selectBrowser, stopBrowser } from './browser.mjs';

const baseline = process.argv.includes('--baseline');
const fallback = process.argv.includes('--fallback');
const browser = selectBrowser({optional: true});
if (!browser?.shell) {
  console.log('SKIP: chrome-headless-shell unavailable');
  process.exit(0);
}
const root = await mkdtemp(join(tmpdir(), 'lamp-browser-'));
const profile = join(root, 'profile');
await mkdir(profile);
const backend = spawn(process.env.PYTHON ?? 'python', ['-X', 'utf8', '-B', '-u', '-c', `
import json, sys, time
from pathlib import Path
from PIL import Image
from discprobe import editor_colour, editor_ops, editor_preview, simulate_a3, webui

root = Path(sys.argv[1])
if sys.argv[2] == 'true':
    def timed(module, name):
        original = getattr(module, name)
        def measure(*args, **kwargs):
            start = time.perf_counter()
            result = original(*args, **kwargs)
            print(name, round((time.perf_counter()-start)*1000, 1), file=sys.stderr)
            return result
        setattr(module, name, measure)

    art = root / 'lamp-art.png'
    image = Image.new('RGB', (24, 24))
    image.putdata([(x*11, y*11, 255-x*11) for y in range(24) for x in range(24)])
    image.save(art)
    rig = editor_colour.rig_data()
    work = editor_colour.design(art, rig['phones'][0]['id'], rig['heights'][0]['ruler_cm'])
    print(json.dumps(work))
    timed(editor_ops, 'compose')
    timed(simulate_a3, 'render')
    timed(editor_preview, 'png_bytes')

with webui.Server(webui.Backend(root, drive_provider=lambda: []), 0) as server:
    print(f'http://127.0.0.1:{server.server_port}')
    server.serve_forever()
`, root, String(baseline)], {stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true});

let child;
try {
  const lines = createInterface({input: backend.stdout})[Symbol.asyncIterator]();
  const work = baseline ? JSON.parse((await lines.next()).value) : null;
  const url = (await lines.next()).value;
  assert.match(url ?? '', /^http:\/\/127\.0\.0\.1:/);
  child = launchBrowser(browser, profile, [
    '--remote-debugging-pipe', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
    ...(baseline || fallback ? [] : ['--enable-gpu', '--enable-unsafe-webgpu', '--enable-unsafe-swiftshader',
      '--use-webgpu-adapter=swiftshader', '--use-gl=angle',
      `--use-angle=${process.platform === 'win32' ? 'd3d11-warp' : 'swiftshader'}`,
      '--disable-gpu-sandbox']), 'about:blank',
  ], {disableGpu: baseline || fallback, stdio: ['ignore', 'ignore', 'inherit', 'pipe', 'pipe']});
  let id = 0, buffer = '';
  const pending = new Map();
  child.stdio[4].setEncoding('utf8');
  child.stdio[4].on('data', chunk => {
    buffer += chunk;
    for (let end; (end = buffer.indexOf('\0')) >= 0;) {
      const message = JSON.parse(buffer.slice(0, end));
      buffer = buffer.slice(end + 1);
      pending.get(message.id)?.(message);
    }
  });
  let sessionId;
  const cdp = (method, params = {}) => new Promise((resolve, reject) => {
    const token = ++id;
    const timer = setTimeout(() => { pending.delete(token); reject(Error(`${method} timed out`)); }, 120000);
    pending.set(token, message => {
      clearTimeout(timer);
      pending.delete(token);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    });
    child.stdio[3].write(JSON.stringify({id: token, method, params, sessionId}) + '\0');
  });
  console.log('Browser', (await cdp('Browser.getVersion')).product);
  const {targetInfos} = await cdp('Target.getTargets');
  ({sessionId} = await cdp('Target.attachToTarget', {targetId: targetInfos.find(tab => tab.type === 'page').targetId, flatten: true}));
  const navigation = await cdp('Page.navigate', {url: `${url.replace('127.0.0.1', 'localhost')}/home/?lampGpu=${baseline ? 0 : 1}`});
  assert.equal(navigation.errorText, undefined);
  const evaluate = async (fn, ...args) => {
    const expression = `(${fn})(${args.map(value => JSON.stringify(value)).join(',')})`;
    const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
    return result.result.value;
  };
  await evaluate(() => document.readyState === 'complete' || new Promise(resolve => addEventListener('load', resolve, {once:true})));
  if (baseline) {
    for (const width of [1440, 390]) {
      await cdp('Emulation.setDeviceMetricsOverride', {width, height: 900, deviceScaleFactor: 1, mobile: false});
      const result = await evaluate(async work => {
        const {LampPreview, target} = await import('/home/design/editor-lamp.mjs');
        const {ColourPreview} = await import('/home/design/colour-preview.mjs');
        const {migrate} = await import('/home/design/editor-ops.mjs');
        const screen = .88 * Math.min(innerWidth, innerHeight);
        const doc = migrate({media: 'dvd', layers: work.layers, dither: 'ordered'});
        const pose = angle => ({camera: [20, 85, 330], flash: [-23.66, 104.79, 330], rotate: angle});
        let signal;
        const next = () => new Promise(resolve => { signal = resolve; });
        const lamp = new LampPreview({onChange: () => signal?.()});
        const mono = [];
        for (let angle = 17; angle < 21; angle++) {
          const input = {rev: 1, document: () => doc, pose: pose(angle), screen};
          const start = performance.now();
          const frames = [];
          do {
            const changed = next();
            lamp.view(input);
            await changed;
            if (lamp.phase === 'error') throw Error(lamp.error);
            if (lamp.shown && lamp.shown.id !== frames.at(-1)?.id) {
              frames.push({...lamp.stats.at(-1), id: lamp.shown.id, at: performance.now() - start});
            }
          } while (frames.length < 2);
          mono.push(frames.map(({id, ...frame}) => frame));
        }
        lamp.dispose();
        const colour = new ColourPreview(() => signal?.());
        const core = [];
        const fetchOriginal = window.fetch;
        let sent;
        window.fetch = (...args) => { sent = performance.now(); return fetchOriginal(...args); };
        try {
          for (let angle = 17; angle < 21; angle++) {
            const prepared = next(), start = performance.now();
            colour.view({rev: 1, document: () => work, pose: pose(angle), screen});
            await prepared;
            if (colour.phase !== 'ready') throw Error(colour.error);
            const done = performance.now();
            core.push({size: colour.frame.image.width, roundTrip: done - sent, visible: done - start});
          }
        } finally { window.fetch = fetchOriginal; colour.dispose(); }
        return {viewport: [innerWidth, innerHeight], screen, quick: target(screen, true), fine: target(screen, false), mono, core};
      }, work);
      console.log(JSON.stringify(result));
    }
  } else {
    const adapter = await evaluate(async () => {
      const adapter = await navigator.gpu?.requestAdapter();
      if (!adapter) return null;
      const {vendor, architecture, device, description, isFallbackAdapter} = adapter.info;
      return {vendor, architecture, device, description, isFallbackAdapter};
    });
    if (!adapter) {
      const result = await evaluate(async () => {
        const {LampPreview} = await import('/home/design/editor-lamp.mjs');
        const {migrate} = await import('/home/design/editor-ops.mjs');
        let signal;
        const lamp = new LampPreview({onChange: () => signal()});
        const input = {rev: 1, document: () => migrate({media: 'dvd', layers: []}), screen: 600,
          pose: {camera: [0, 70, 330], flash: [-43.66, 89.79, 330]}};
        try {
          do {
            const changed = new Promise(resolve => { signal = resolve; });
            lamp.view(input);
            await changed;
            if (lamp.phase === 'error') throw Error(lamp.error);
          } while (!lamp.shown);
          return {gpu: lamp.gpu, width: lamp.shown.image.width, backend: lamp.stats.at(-1).backend};
        } finally { lamp.dispose(); }
      });
      assert.deepEqual(result, {gpu: false, width: 384, backend: 'cpu'});
      console.log('SKIP GPU parity: no adapter. Verified CPU fallback', result);
    } else {
      assert(!fallback, 'GPU adapter exposed with --disable-gpu');
      assert.match(Object.values(adapter).join(' '), /swiftshader/i, 'only SwiftShader is allowed');
      assert.equal(adapter.isFallbackAdapter, true);
      console.log('Software adapter', adapter);
      const result = await evaluate(async () => {
        const {LampGpu} = await import('/home/design/lamp-gpu.mjs');
        const {loadTables, coverageFrom, render} = await import('/home/design/lamp-optics.mjs');
        const {migrate, compose, grid, base64, selection} = await import('/home/design/editor-ops.mjs');
        const {burnDocument} = await import('/home/design/export-rules.mjs');
        const {LampPreview} = await import('/home/design/editor-lamp.mjs');
        const [meta, bin] = await Promise.all([
          fetch('/home/design/lamp-a3v3.json').then(response => response.json()),
          fetch('/home/design/lamp-a3v3.bin').then(response => response.arrayBuffer()),
        ]);
        const T = loadTables(meta, bin);
        const gpu = await LampGpu.create(T);
        const base = {camera: [0, 70, 330], flash: [-43.66, 89.79, 330], rotate: 0};
        const rotated = {camera: [20, 85, 330], flash: [-23.66, 104.79, 330], rotate: 17};
        const desk = {camera: [0, 28.45, 206.5], flash: [0, 76.35, 206.5], rotate: 200, delta_scale: .93};
        const n = 200, mats = [{id: 'background', spec: 'B9'}, {id: 'dark', spec: 'A5'},
          {id: 'recorded', spec: 'RND'}, {id: 'stretched', spec: '0102030405', period_um: 1.3}];
        const labels = Uint8Array.from({length: n * n}, (_, i) => (Math.floor(i / n / 9) + Math.floor(i % n / 7)) % 4);
        const mixed = Float32Array.from(labels, (_, i) => i % 7 === 0 ? .5 : NaN);
        const blocks = coverageFrom(labels, mixed, n, mats);
        const art = [];
        for (let y = 0; y < 24; y++) for (let x = 0; x < 24; x++) art.push(x * 11, y * 11, 255 - x * 11, 255);
        const doc = migrate({media: 'dvd', dither: 'ordered', layers: [
          {id: 1, kind: 'image', name: 'lamp fixture', width: 116, x: 0, y: 0, w: 24, h: 24,
            raster: {width: 24, height: 24, rgba: btoa(String.fromCharCode(...art))}},
        ]});
        const share = new Float32Array(1024 ** 2).fill(NaN);
        const composed = coverageFrom(compose(doc, grid(1024), {share}), share, 1024, doc.materials);
        // The ring and greyscale artwork from test_lamp_optics.py's document regression.
        const pixels = new Uint8Array(96 * 96 * 4);
        for (let y = 0; y < 96; y++) for (let x = 0; x < 96; x++) {
          const grey = Math.max(0, Math.min(255, 40 + 2.2 * x + 30 * Math.sin(y / 9)));
          pixels.set([grey, grey, grey, 255], (y * 96 + x) * 4);
        }
        const maskGrid = grid(60);
        const ring = migrate({media: 'dvd', maskGrid, layers: [
          {id: 1, kind: 'image', name: 'p', x: 0, y: 0, width: 80, w: 96, h: 96, height: 80,
            raster: {width: 96, height: 96, rgba: base64(pixels)}},
        ], selections: [{id: 'ring', bits: base64(selection({tool: 'ring', inner: 47, outer: 55}, maskGrid))}],
        assignments: [{selection: 'ring', material: 'ring-texture'}]});
        const swatches = (await fetch('/home/design/swatches.json').then(response => response.json())).swatches;
        const material = Object.values(swatches).find(m => T.index.has(m.spec) && m.spec !== 'A5' && m.spec !== 'B9');
        ring.materials.push({...material, id: 'ring-texture', rgb: [90, 200, 120]});
        const ringShare = new Float32Array(512 ** 2).fill(NaN);
        const ringCover = coverageFrom(compose(ring, grid(512), {share: ringShare}), ringShare, 512, ring.materials);
        const compare = async (name, cov, materials, pose, opts) => {
          const cpuStart = performance.now();
          const expected = render(T, cov, materials, pose, opts);
          const cpuMs = performance.now() - cpuStart;
          const start = performance.now();
          const actual = await gpu.render(cov, materials, pose, opts);
          const ms = performance.now() - start;
          const counts = new Uint32Array(256);
          let max = 0, alpha = 0, at;
          for (let i = 0; i < expected.rgba.length; i++) {
            const difference = Math.abs(expected.rgba[i] - actual.rgba[i]);
            if (i % 4 === 3) { if (difference) alpha++; continue; }
            counts[difference]++;
            if (difference > max) { max = difference; at = [Math.floor(i / 4) % opts.size, Math.floor(i / 4 / opts.size), expected.rgba[i], actual.rgba[i]]; }
          }
          let p999 = 0, seen = counts[0];
          while (seen < Math.ceil(opts.size ** 2 * 3 * .999)) seen += counts[++p999];
          return {name, rotate: pose.rotate, side: opts.size, k: opts.k, max, p999, alpha, at, ms, cpuMs, corrected: actual.corrected,
            exposureError: Math.abs(expected.level - actual.level) / expected.level};
        };
        const cases = [];
        for (const [pose, size, k, paper, exposure] of [[base, 200, 1, false, 0], [rotated, 200, 3, true, .5],
          [desk, 201, 2, false, -1], [{...desk, rotate: 90}, 343, 1, false, 0]]) {
          cases.push(await compare('mixed labels', blocks, mats, pose, {size, k, paper, exposure, annulus: [24, 58]}));
        }
        for (const size of [792, 343]) {
          for (const k of [1, size === 792 ? 3 : 6]) {
            cases.push(await compare('dithered document', composed, doc.materials, rotated, {size, k, annulus: doc.annulus_mm}));
          }
        }
        for (const tone of ['photo', 'eye']) {
          cases.push(await compare(tone, blocks, mats, rotated, {size: 201, k: 3, tone, exposure: .5, annulus: [24, 58]}));
        }
        cases.push(await compare('ring and grey artwork', ringCover, ring.materials, {...desk, rotate: 30}, {size: 256, k: 3, annulus: ring.annulus_mm}));
        const bw = burnDocument(ring, 'dvd', 'bw').doc;
        if (bw.materials.some(m => !['A5', 'B9'].includes(m.spec))) throw Error('Unexpected black-and-white material');
        const bwShare = new Float32Array(512 ** 2).fill(NaN);
        const bwCover = coverageFrom(compose(bw, grid(512), {share: bwShare}), bwShare, 512, bw.materials);
        cases.push(await compare('ring and grey artwork, black and white', bwCover, bw.materials,
          {...desk, rotate: 30}, {size: 256, k: 3, annulus: bw.annulus_mm}));
        const uploaded = gpu.covers.size;
        gpu.resetCoverage();
        const reset = gpu.covers.size;
        gpu.device.destroy();
        let loss;
        try { await gpu.render(blocks, mats, base, {size: 200, k: 1}); } catch (error) { loss = error.message; }
        const worker = [];
        for (const screen of [792, 343]) {
          let signal;
          const lamp = new LampPreview({onChange: () => signal()});
          try {
            for (let angle = 17; angle < 21; angle++) {
              const start = performance.now();
              const input = {rev: 1, document: () => doc, pose: {...rotated, rotate: angle}, screen};
              const frames = [];
              do {
                const changed = new Promise(resolve => { signal = resolve; });
                lamp.view(input);
                await changed;
                if (lamp.phase === 'error') throw Error(lamp.error);
                if (lamp.shown && lamp.shown.id !== frames.at(-1)?.id) {
                  frames.push({...lamp.stats.at(-1), id: lamp.shown.id, at: performance.now() - start});
                }
              } while (frames.length < 2);
              worker.push(frames);
            }
          } finally { lamp.dispose(); }
        }
        return {cases, worker, uploaded, reset, loss};
      });
      console.log(JSON.stringify(result));
      assert(result.loss, 'device loss makes further renders fail');
      assert.equal(result.uploaded, 4, 'stable coverage uploads once across poses and sample counts');
      assert.equal(result.reset, 0, 'revision clears coverage buffers');
      for (const frames of result.worker) {
        assert.deepEqual(frames.map(frame => frame.backend), ['webgpu', 'webgpu']);
        assert.equal(frames[0].size, frames[1].size, 'drag renders are full size');
        assert.equal(frames[0].k, 1);
        assert(frames[1].k > 1);
      }
      for (const sample of result.cases) {
        assert(sample.p999 <= 1 && sample.max <= 3 && sample.alpha === 0 && sample.exposureError < .001, JSON.stringify(sample));
      }
    }
  }
} finally {
  if (child) {
    if (child.exitCode === null && child.signalCode === null && child.stdio[3].writable) {
      const exited = once(child, 'exit');
      child.stdio[3].write(JSON.stringify({id: Number.MAX_SAFE_INTEGER, method: 'Browser.close'}) + '\0', () => {});
      await Promise.race([exited, delay(3000, undefined, {ref: false})]);
    }
    await stopBrowser(child);
  }
  if (backend.exitCode === null) { const exited = once(backend, 'exit'); backend.kill(); await exited; }
  removeProfile(root, tmpdir());
}
