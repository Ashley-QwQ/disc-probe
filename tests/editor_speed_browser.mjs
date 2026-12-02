// TEMP must point to a directory with room for headless-shell's profile and these artifacts.
// node tests/editor_speed_browser.mjs <output directory> [baseline git revision] [--verify-export]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {once} from 'node:events';
import {createWriteStream} from 'node:fs';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {extname, join, resolve, sep} from 'node:path';
import {pipeline} from 'node:stream/promises';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';

const verifyExport = process.argv.includes('--verify-export');
const [destination, revision] = process.argv.slice(2).filter(a => a !== '--verify-export');
assert.ok(destination, 'Specify an output directory');
const excluded = /b[l]ind/i;
const out = resolve(destination), home = resolve('discprobe/web/home'), fonts = resolve(home, '../fonts');
assert.ok(![out, home, fonts].some(p => excluded.test(p)));
const browser = selectBrowser();
assert.ok(browser.shell, 'This benchmark requires chrome-headless-shell');
await mkdir(out, {recursive: true});
const baseline = new Map();
if (revision) {
  for (const path of ['design.js', 'design/editor-ui.mjs', 'design/editor-ops.mjs', 'kit/shared.js']) {
    baseline.set(resolve(home, path), execFileSync('git', ['show', `${revision}:discprobe/web/home/${path}`]));
  }
}

// Runs inside the page. Raster fixtures are deterministic and never leave localhost.
async function fixture() {
  const design = await import('/home/design.js');
  const item = {id: 'speed-dvd', kind: 'measured', name: 'Fixture DVD', s: 'measured', geo: 'fixture-geo.json', measured_mm: [24, 58]};
  const $ = id => document.getElementById(id);
  const api = {$, lang: () => 'en', T: () => ({}), current: () => ({col: 'dvd', item}),
    catalogue: () => [item], focusDisc: () => null, reduce: true, nextWhy() {}, state: () => ({})};
  design.start(api, {newPlan: true, fly: false, name: 'Editor speed'});
  const actions = design.editorActions(), state = actions.state;
  const layer = () => state().layers.find(l => l.id === state().selected);
  const frame = () => new Promise(requestAnimationFrame);
  const painted = async () => { await frame(); await frame(); };
  function until(test) {
    return new Promise((resolve, reject) => {
      const timeout = performance.now() + 240000;
      function poll() {
        if (test()) resolve();
        else if (performance.now() > timeout) reject(Error('Editor condition timed out'));
        else requestAnimationFrame(poll);
      }
      poll();
    });
  }
  const time = async fn => { const start = performance.now(); await fn(); return performance.now() - start; };
  let pointerId;
  addEventListener('pointerdown', e => { pointerId = e.pointerId; }, true);
  function points(kind) {
    const {surface} = actions.editor.h.dom(), bounds = surface.getBoundingClientRect();
    const v = actions.editor.h.view(), l = layer(), a = l.rot * Math.PI / 180;
    const cx = bounds.x + v.cx + l.x * v.s, cy = bounds.y + v.cy + l.y * v.s;
    const w = l.width * v.s / 2, h = w * l.h / l.w;
    const u = kind === 'scale' ? w : 0, t = kind === 'scale' ? h : kind === 'rotate' ? -h - 28 : 0;
    return {cx, cy, x: cx + u * Math.cos(a) - t * Math.sin(a), y: cy + u * Math.sin(a) + t * Math.cos(a)};
  }
  async function gesture(kind, p) {
    const canvas = actions.editor.h.dom().canvas, before = [layer().x, layer().width, layer().rot];
    const times = [];
    let start = await frame();
    for (let i = 1; i <= 60; i++) {
      const step = i / 60, angle = step * .3, dx = p.x - p.cx, dy = p.y - p.cy;
      const [x, y] = kind === 'move' ? [p.x + 58 * step, p.y + 17 * step] : kind === 'scale' ?
        [p.x + dx * step * .25, p.y + dy * step * .25] :
        [p.cx + dx * Math.cos(angle) - dy * Math.sin(angle), p.cy + dx * Math.sin(angle) + dy * Math.cos(angle)];
      canvas.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, pointerId, pointerType: 'mouse',
        buttons: 1, clientX: x, clientY: y}));
      const end = await frame();
      times.push(end - start);
      start = end;
    }
    const changed = kind === 'move' ? layer().x !== before[0] : kind === 'scale' ?
      layer().width !== before[1] : layer().rot !== before[2];
    if (!changed) throw Error(`${kind} did not change the layer`);
    return times;
  }
  function input(key, value) {
    const field = document.querySelector(`.fbar input[data-k="${key}"]`);
    field.focus({preventScroll: true});
    field.value = value;
    field.dispatchEvent(new Event('input', {bubbles: true}));
  }

  let fixtures, saved;
  window.showSaveFilePicker = async () => ({name: 'Editor speed.discdesign', async createWritable() {
    let contents;
    return {async write(text) { contents = text; }, async close() { saved = contents; }};
  }});
  const file = (canvas, name, type) => new Promise(resolve => canvas.toBlob(blob =>
    resolve(new File([blob], name, {type})), type, .86));
  window.speed = {
    ready: () => actions.editor.palette && document.fonts.status === 'loaded',
    async fixtures() {
      const canvas = document.createElement('canvas');
      canvas.width = 6000; canvas.height = 4000;
      const g = canvas.getContext('2d');
      const sky = g.createLinearGradient(0, 0, 5000, 4000);
      sky.addColorStop(0, '#1a4664'); sky.addColorStop(.6, '#f1ad72'); sky.addColorStop(1, '#273832');
      g.fillStyle = sky; g.fillRect(0, 0, 6000, 4000);
      let seed = 1201;
      const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32;
      for (let i = 0; i < 22000; i++) {
        const x = rand() * 6000, y = rand() * 4000, r = 5 + rand() * 65;
        g.fillStyle = `rgba(${Math.floor(x / 24)},${Math.floor(y / 16)},${Math.floor(rand() * 255)},.14)`;
        g.beginPath(); g.ellipse(x, y, r, r / 2, rand() * 4, 0, 2 * Math.PI); g.fill();
      }
      fixtures = [await file(canvas, 'photo.jpg', 'image/jpeg')];
      canvas.width = canvas.height = 2000;
      for (let i = 0; i < 8; i++) {
        g.clearRect(0, 0, 2000, 2000);
        const ink = g.createRadialGradient(1000, 1000, 0, 1000, 1000, 975);
        ink.addColorStop(0, `hsla(${i * 43}, 70%, 45%, .85)`);
        ink.addColorStop(1, `hsla(${i * 43 + 30}, 80%, 68%, 0)`);
        g.fillStyle = ink; g.fillRect(0, 0, 2000, 2000);
        g.fillStyle = 'rgba(255,255,255,.32)'; g.fillRect(150 + 79 * i, 350, 130, 840);
        fixtures.push(await file(canvas, `overlay-${i}.png`, 'image/png'));
      }
      canvas.width = canvas.height = 240;
      g.fillStyle = '#b85d39'; g.fillRect(16, 16, 205, 205);
      fixtures.push(await file(canvas, 'detail.png', 'image/png'));
    },
    async imports() {
      const times = [];
      for (const source of fixtures) times.push(await time(async () => { await actions.importFiles([source]); await painted(); }));
      if (state().layers.length !== 10) throw Error('Expected ten imported layers');
      // Spread visible layers to give the canvas overlapping alpha and transformed edges.
      state().layers.forEach((l, i) => Object.assign(l, i === 9 ? {width: 42} :
        {x: (i % 3 - 1) * 9, y: (i % 2) * 12 - 6, rot: i * 3, opacity: i ? .64 : 1}));
      actions.editor.h.changed();
      await painted();
      return times;
    },
    points, gesture,
    async widths() {
      const times = [];
      let start = await frame();
      for (let i = 0; i < 60; i++) {
        input('width', 52 + i / 4);
        const end = await frame();
        times.push(end - start);
        start = end;
      }
      document.activeElement.blur();
      return times;
    },
    historySetup() {
      for (let i = 0; i < 50; i++) input(i % 2 ? 'x' : 'y', 4 + i / 7);
      document.activeElement.blur();
      if (state().past.length < 50) throw Error('Expected fifty separate history entries');
      return [layer().x, layer().y];
    },
    position: () => [layer().x, layer().y],
    async history(direction) {
      const times = [], before = state().future.length;
      for (let i = 0; i < 50; i++) times.push(await time(async () => { actions[direction](); await painted(); }));
      if (state().future.length !== before + (direction === 'undo' ? 50 : -50)) throw Error('History did not advance');
      return times;
    },
    async save() {
      saved = undefined;
      return time(async () => {
        document.querySelector('#ed-files [data-a="save"]').dispatchEvent(new MouseEvent('click', {bubbles: true, shiftKey: true}));
        await until(() => saved !== undefined && !state().dirty);
      });
    },
    async digest() {
      const data = new Blob([saved]);
      const hash = await crypto.subtle.digest('SHA-256', await data.arrayBuffer());
      return {bytes: data.size, sha256: Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, '0')).join('')};
    },
    async writeArtifact() {
      const response = await fetch('/artifact', {method: 'POST', body: new Blob([saved])});
      if (!response.ok) throw Error('Could not write local project artifact');
    },
    async open() {
      state().past.length = state().future.length = 0;
      const source = new File([saved], 'Editor speed.discdesign', {type: 'application/json'});
      const old = state().layers;
      const ms = await time(async () => { await actions.openProject(source); await painted(); });
      if (state().layers === old || state().layers.length !== 10 || state().dirty) throw Error('Project did not open fully');
      state().past.length = 0;
      return ms;
    },
    async navigate(mode) {
      return time(async () => {
        $(mode === 'preview' ? 'next' : 'back').click();
        await until(() => document.documentElement.dataset.mode === mode);
        await painted();
      });
    },
    canvas(mode) {
      const canvas = mode === 'preview' ? document.querySelector('.ws.pv canvas') : actions.editor.h.dom().canvas;
      return canvas.toDataURL('image/png').split(',')[1];
    },
    projection: () => actions.editor.preview(1200, true).toDataURL('image/png').split(',')[1],
    makeFile() {
      state().item.s = 'good';
      api.backend = {mock: true};
      return design.makeBurnFile();
    },
  };
}

const html = (await readFile(join(home, 'index.html'), 'utf8'))
  .replace('data-handshake="pending"', 'data-handshake="fixture" data-motion="off" data-theme="light"')
  .replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '').replace('<head>', '<head><base href="/home/">')
  .replace('</body>', `<script type="module">(${fixture})();</script></body>`);
const mime = {'.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
  '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2'};
const profile = await mkdtemp(join(out, 'profile-'));
const exportEvidence = {};
const json = (res, data) => res.writeHead(200, {'Content-Type': 'application/json'}).end(JSON.stringify(data));
const server = createServer(async (req, res) => {
  try {
    const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    if (path === '/') return res.writeHead(200, {'Content-Type': 'text/html; charset=utf-8'}).end(html);
    if (path === '/api/state') return json(res, {});
    if (verifyExport && path === '/artifact' && req.method === 'POST') {
      await pipeline(req, createWriteStream(join(out, 'work.discdesign')));
      return res.writeHead(204).end();
    }
    if (verifyExport && path === '/api/compose') {
      const hash = createHash('sha256');
      let bytes = 0;
      for await (const chunk of req) { bytes += chunk.length; hash.update(chunk); }
      exportEvidence.compose = {bytes, sha256: hash.digest('hex')};
      return json(res, {design_npy: 'fixture.npy', textures: 'B9,A5', textures_used: ['B9', 'A5']});
    }
    if (verifyExport && path === '/api/run') {
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      exportEvidence.run = JSON.parse(Buffer.concat(chunks).toString('utf8'));
      return json(res, {job: 'fixture'});
    }
    if (verifyExport && path === '/api/events') {
      return res.writeHead(200, {'Content-Type': 'text/event-stream'}).end('event: done\ndata: {"job":"fixture","exit":0}\n\n');
    }
    if (verifyExport && path === '/api/iso') return json(res, {bytes: 204800, sectors: 100});
    const root = path.startsWith('/fonts/') ? fonts : home;
    const file = resolve(root, path.slice(root === fonts ? 7 : 6));
    if ((!path.startsWith('/home/') && !path.startsWith('/fonts/')) || !file.startsWith(root + sep) || excluded.test(file)) {
      return res.writeHead(404).end();
    }
    const body = baseline.get(file) ?? await readFile(file);
    res.writeHead(200, {'Content-Type': mime[extname(file)] ?? 'application/octet-stream'}).end(body);
  } catch { res.writeHead(404).end(); }
}).listen(0, '127.0.0.1');

let child, socket, sequence = 0;
const pending = new Map(), errors = [];
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++sequence;
  const timer = setTimeout(() => { pending.delete(id); reject(Error(`${method} timed out`)); }, 300000);
  pending.set(id, message => {
    clearTimeout(timer);
    if (message.error) reject(Error(JSON.stringify(message.error)));
    else resolve(message.result);
  });
  socket.send(JSON.stringify({id, method, params}));
});
async function run(expression) {
  const result = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description ?? JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
async function waitFor(probe, name) {
  for (let i = 0; i < 300; i++) {
    const value = await probe();
    if (value) return value;
    await delay(100);
  }
  throw Error(`${name} timed out`);
}
const modeShot = async (name, mode = 'design') => {
  const data = await run(`speed.canvas(${JSON.stringify(mode)})`);
  await writeFile(join(out, `${name}.png`), Buffer.from(data, 'base64'));
};
const mouse = (type, {x, y}) => send('Input.dispatchMouseEvent', {type, x, y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1});
async function heap() {
  const raw = await send('Runtime.getHeapUsage');
  await send('HeapProfiler.collectGarbage');
  return {raw, collected: await send('Runtime.getHeapUsage')};
}
function summary(values) {
  const sorted = [...values].sort((a, b) => a - b), at = p => sorted[Math.ceil(p * sorted.length) - 1];
  return {n: sorted.length, p50: at(.5), p95: at(.95), max: at(1)};
}

try {
  await once(server, 'listening');
  child = launchBrowser(browser, profile, ['--mute-audio', '--disable-component-update', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
    {disableGpu: true, stdio: 'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(child), 'utf8').catch(() => '')).split(/\r?\n/)[0], 'DevTools port');
  const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
    if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
  };
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Profiler.enable');
  await send('Profiler.setSamplingInterval', {interval: 1000});
  await send('Emulation.setDeviceMetricsOverride', {width: 1440, height: 900, deviceScaleFactor: 1, mobile: false});
  await send('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});
  for (const rate of verifyExport ? [1] : [1, 4]) {
    await send('Emulation.setCPUThrottlingRate', {rate});
    await send('Page.navigate', {url: `http://127.0.0.1:${server.address().port}/?rate=${rate}`});
    await waitFor(() => run('window.speed && !!speed.ready()'), 'Editor ready');
    const measurements = {};
    const measure = async (name, action) => {
      if (rate === 1) await send('Profiler.start');
      const result = await action();
      if (rate === 1) {
        const {profile} = await send('Profiler.stop');
        await writeFile(join(out, `${name}.cpuprofile`), JSON.stringify(profile));
      }
      measurements[name] = {samples: result, ...summary(result)};
      console.log(`${rate}x ${name} ${JSON.stringify(summary(result))}`);
    };
    await run('speed.fixtures()');
    if (verifyExport) {
      await run('speed.imports()');
      await modeShot('design');
      await writeFile(join(out, 'projection.png'), Buffer.from(await run('speed.projection()'), 'base64'));
      await run('speed.save()');
      await run('speed.writeArtifact()');
      exportEvidence.project = await run('speed.digest()');
      const result = await run('speed.makeFile()');
      assert.ok(exportEvidence.compose.bytes > 100000000);
      assert.match(exportEvidence.run.args.output, /^iso\/[^/]+-20um-\d{14}-[0-9a-f]{8}\.iso$/);
      assert.equal(result.path, exportEvidence.run.args.output);
      exportEvidence.run.args.output = exportEvidence.run.args.output.replace(/-\d{14}-[0-9a-f]{8}\.iso$/, '-<stamp>-<id>.iso');
      result.path = exportEvidence.run.args.output;
      assert.deepEqual(errors, []);
      await writeFile(join(out, 'export.json'), JSON.stringify({...exportEvidence, result}, null, 2));
      console.log('PASS export projection and compose/run request captured');
      break;
    }
    const memory = {empty: await heap()};
    await measure('import', () => run('speed.imports()'));
    measurements.photo = summary(measurements.import.samples.slice(0, 1));
    measurements.overlays = summary(measurements.import.samples.slice(1, 9));
    await modeShot(`${rate}x-imported`);
    for (const kind of ['move', 'scale', 'rotate']) {
      const point = await run(`speed.points('${kind}')`);
      await mouse('mousePressed', point);
      await measure(kind, () => run(`speed.gesture('${kind}', ${JSON.stringify(point)})`));
      await mouse('mouseReleased', point);
    }
    await measure('width', () => run('speed.widths()'));
    const pose = await run('speed.historySetup()');
    memory.beforeUndo = await heap();
    await measure('undo', () => run("speed.history('undo')"));
    memory.afterUndo = await heap();
    await measure('redo', () => run("speed.history('redo')"));
    memory.afterRedo = await heap();
    assert.deepEqual(await run('speed.position()'), pose);
    await modeShot(`${rate}x-edited`);
    const repeat = async (action, count = 3) => {
      const times = [];
      for (let i = 0; i < count; i++) times.push(await run(action));
      return times;
    };
    await measure('save', () => repeat('speed.save()'));
    const project = await run('speed.digest()');
    await measure('open', () => repeat('speed.open()'));
    memory.afterOpen = await heap();
    await modeShot(`${rate}x-reopened`);
    const entering = [], returning = [];
    await measure('round-trip', async () => {
      const samples = [];
      for (let i = 0; i < 3; i++) {
        const enter = await run('speed.navigate("preview")');
        if (!i) await modeShot(`${rate}x-export`, 'preview');
        const back = await run('speed.navigate("design")');
        entering.push(enter); returning.push(back); samples.push(enter + back);
      }
      return samples;
    });
    measurements.export = {samples: entering, ...summary(entering)};
    measurements.back = {samples: returning, ...summary(returning)};
    memory.afterRoundTrip = await heap();
    await modeShot(`${rate}x-returned`);
    assert.deepEqual(errors, []);
    await writeFile(join(out, `${rate}x.json`), JSON.stringify({rate, pose, project, memory, measurements}, null, 2));
  }
} finally {
  if (child) await stopBrowser(child, socket);
  server.close();
  removeProfile(profile, out);
}
