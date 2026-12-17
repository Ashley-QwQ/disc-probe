// Offline editor. Measurements use the screen disc outline and the CSS opening.
import {launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { extname, join, resolve, sep } from 'node:path';

const home = resolve('discprobe/web/home');
const browser = selectBrowser({legacy: ['KIT_TEST_BROWSER'], edgeOnly: process.env.EDITOR_FIT_NATIVE_ZOOM === '1'});
const nativeZoom = !browser.shell;
const fonts = resolve(home, '../fonts');
const out = resolve(process.env.EDITOR_FIT_OUT ?? tmpdir());
const phase = process.env.EDITOR_FIT_PHASE;
const baseline = phase === 'before' && process.env.EDITOR_FIT_BASE;
const baselineDesign = baseline && execFileSync('git', ['show', baseline + ':discprobe/web/home/design.js']);
const shots = phase && join(out, 'shots', phase);
if (shots) await mkdir(shots, { recursive: true });
await mkdir(out, { recursive: true });
const profile = await mkdtemp(join(out, 'editor-fit-'));
const extension = join(profile, 'test-zoom');
if (nativeZoom) {
  await mkdir(extension);
  await writeFile(join(extension, 'manifest.json'), JSON.stringify({
    manifest_version: 3, name: 'Editor fit test zoom', version: '1.0', permissions: ['tabs'],
    background: { service_worker: 'zoom.js' },
  }));
  await writeFile(join(extension, 'zoom.js'), 'chrome.runtime.onInstalled.addListener(() => {});');
}
const html = (await readFile(join(home, 'index.html'), 'utf8'))
  .replace('data-handshake="pending"', 'data-handshake="fixture" data-theme="light"')
  .replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '').replace('<head>', '<head><base href="/home/">')
  .replace('</body>', `<script type="module">
    import * as design from './design.js';
    const item = { kind: 'unset', name: 'DVD', mid: '', s: 'none' };
    const api = { $: id => document.getElementById(id), lang: () => window.fixtureLanguage ?? 'en',
      T: () => ({}), current: () => ({ col: 'dvd', item }), focusDisc: () => null,
      reduce: false, nextWhy() {}, state: () => ({}) };
    window.design = design;
    window.enter = (options = {}) => {
      const done = design.start(api, { newPlan: true, noDisc: true, fly: false,
        name: 'Short window DVD', ...options });
      window.actions = design.editorActions();
      return done;
    };
    window.measure = () => {
      const { cv, canvas, surface, shadow, zoom } = actions.editor.h.dom();
      const { s, dpr } = actions.editor.h.view();
      const frame = cv.getBoundingClientRect(), disc = shadow.getBoundingClientRect();
      const stage = surface.getBoundingClientRect();
      const x = disc.x + disc.width / 2, y = disc.y + disc.height / 2;
      const alpha = (x, y) => canvas.getContext('2d').getImageData(
        Math.round((x - stage.x) * canvas.width / stage.width),
        Math.round((y - stage.y) * canvas.height / stage.height), 1, 1).data[3];
      const rims = disc.width > 8 && !canvas.style.transform ? [
        alpha(x, disc.top + 2), alpha(x, disc.bottom - 2),
        alpha(disc.left + 2, y), alpha(disc.right - 2, y),
      ] : [];
      return { frame: frame.toJSON(), disc: disc.toJSON(), stage: stage.toJSON(),
        rims, s, dpr, zoom: zoom.textContent, view: actions.state().view,
        mask: getComputedStyle(surface).maskPosition, transform: getComputedStyle(canvas).transform,
        window: [innerWidth, innerHeight, devicePixelRatio] };
    };
  </script></body>`);
const mime = { '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const server = createServer(async (req, res) => {
  try {
    const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    if (path === '/') {
      res.setHeader('Content-Type', 'text/html;charset=utf-8');
      res.end(html);
      return;
    }
    const file = path.startsWith('/fonts/') ? resolve(fonts, path.slice(7)) : resolve(home, path.slice(6));
    if ((!path.startsWith('/home/') && !path.startsWith('/fonts/')) ||
        (!file.startsWith(home + sep) && !file.startsWith(fonts + sep)) || /b[l]ind/i.test(file)) {
      res.writeHead(404).end();
      return;
    }
    const body = baselineDesign && file === join(home, 'design.js') ? baselineDesign : await readFile(file);
    res.setHeader('Content-Type', mime[extname(file)] ?? 'application/octet-stream');
    res.end(body);
  } catch {
    res.writeHead(404).end();
  }
}).listen(0, '127.0.0.1');
await once(server, 'listening');
const edge = launchBrowser(browser, profile, [
  '--mute-audio', '--remote-debugging-pipe', ...(nativeZoom ? ['--enable-unsafe-extension-debugging'] : []),
  'about:blank',], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], windowsHide: true });

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const dimensions = [[1918, 893], [1366, 768], [1440, 800], [1280, 720]];
const views = ['proj', 'burn', 'lamp'];
const measurements = [], errors = [], pending = new Map();
let seq = 0, buffered = '';
edge.stdio[4].setEncoding('utf8');
edge.stdio[4].on('data', chunk => {
  buffered += chunk;
  let end;
  while ((end = buffered.indexOf('\0')) !== -1) {
    const message = JSON.parse(buffered.slice(0, end));
    buffered = buffered.slice(end + 1);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
    if (message.method === 'Runtime.exceptionThrown') errors.push(message.params);
  }
});
const cdp = (method, params = {}, sessionId) => new Promise((ok, fail) => {
  const id = ++seq;
  const timer = setTimeout(() => { pending.delete(id); fail(Error(method + ' timed out')); }, 30000);
  pending.set(id, message => {
    clearTimeout(timer);
    if (message.error) fail(Error(JSON.stringify(message.error)));
    else ok(message.result);
  });
  edge.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0', err => {
    if (err) { clearTimeout(timer); pending.delete(id); fail(err); }
  });
});
try {
  const extensionId = nativeZoom ? (await cdp('Extensions.loadUnpacked', {path: extension})).id : null;
  let tab, worker;
  for (let i = 0; i < 200 && !(tab && (!nativeZoom || worker)); i++) {
    const { targetInfos } = await cdp('Target.getTargets');
    tab = targetInfos.find(target => target.type === 'page');
    if (nativeZoom) worker = targetInfos.find(target => target.url === `chrome-extension://${extensionId}/zoom.js`);
    if (!tab || (nativeZoom && !worker)) await pause(25);
  }
  assert.ok(tab, 'Browser starts with a fixture tab');
  if (nativeZoom) assert.ok(worker, 'Browser starts with the local zoom extension');
  const attach = async target => (await cdp('Target.attachToTarget', { targetId: target.targetId, flatten: true })).sessionId;
  const pageSession = await attach(tab), zoomSession = nativeZoom ? await attach(worker) : null;
  const send = (method, params) => cdp(method, params, pageSession);
  const run = async (expression, sessionId = pageSession) => {
    const result = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, sessionId);
    assert.ok(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
    return result.result?.value;
  };
  const until = async (expression, attempts = 240) => {
    for (let i = 0; i < attempts; i++) {
      if (await run(expression)) return;
      await pause(25);
    }
    assert.fail(expression);
  };
  const frame = () => run('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
  let screenWidth, screenHeight, scale = 1;
  const viewport = (width, height) => {
    screenWidth = width;
    screenHeight = height;
    return send('Emulation.setDeviceMetricsOverride', {
      width: Math.round(width / scale), height: Math.round(height / scale),
      deviceScaleFactor: scale, mobile: false,
    });
  };
  const browserZoom = async zoom => {
    if (nativeZoom) {
      assert.equal(await run(`(async () => {
        const [tab] = await chrome.tabs.query({ active: true });
        await chrome.tabs.setZoom(tab.id, ${zoom});
        return chrome.tabs.getZoom(tab.id);
      })()`, zoomSession), zoom);
    } else {
      // The shell has no extensions. Give the editor the CSS viewport and DPR of this zoom.
      scale = zoom;
      await viewport(screenWidth, screenHeight);
      assert.deepEqual(await run('[innerWidth, innerHeight]'),
        [Math.round(screenWidth / zoom), Math.round(screenHeight / zoom)]);
    }
    await until(`Math.abs(devicePixelRatio - ${zoom}) < .001`);
  };
  const select = view => run(`document.querySelector('[data-v="${view}"]').click()`);
  const shot = async name => {
    if (name.endsWith('-lamp')) {
      await until('actions.editor.lamp?.phase === "ready"', 1200);
      await frame();
    }
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
  };
  function check(name, m) {
    const { disc, frame } = m;
    const margins = [disc.left - frame.left, frame.right - disc.right,
      disc.top - frame.top, frame.bottom - disc.bottom];
    measurements.push({ name, margins, ...m });
    if (phase === 'before') return;
    assert.ok(disc.width > 8 && margins.every(margin => margin >= 2), JSON.stringify({ name, margins, ...m }));
    assert.ok(m.rims.length === 4 && m.rims.every(alpha => alpha >= 220), JSON.stringify({ name, ...m }));
    assert.equal(m.zoom, 'Fit', name);
  }
  const measure = async (name) => { await frame(); check(name, await run('measure()')); };

  await send('Page.enable');
  await send('Runtime.enable');
  await viewport(1920, 850);
  await send('Page.navigate', {url:`http://127.0.0.1:${server.address().port}/?size=short-guide`});
  await until("location.search === '?size=short-guide' && typeof enter === 'function'");
  await run('enter({batchDeferred:true})');
  await until('!!actions.editor.palette && document.querySelector(".zoomr").textContent === "Fit"');
  if (phase !== 'before') {
    const before = await run('measure()');
    assert.ok(before.disc.top >= before.frame.top && before.disc.bottom <= before.frame.bottom);
    for (let i = 0; i < 3; i++) await send('Input.dispatchMouseEvent', {
      type:'mouseWheel', x:960, y:842, deltaX:0, deltaY:-100,
    });
    await frame();
    assert.equal((await run('measure()')).zoom,'Fit','wheel over the desk outside the opening');
    await run('document.querySelector(".zoomr").click()');
    await frame();
    assert.equal((await run('measure()')).zoom,'Fit');
    await run("dispatchEvent(new KeyboardEvent('keydown',{key:'+'}))");
    await frame();
    assert.notEqual((await run('measure()')).zoom,'Fit');
    await run('document.querySelector(".zoomr").click()');
    await frame();
    assert.deepEqual((await run('measure()')).disc,before.disc);
    await viewport(390,844);
    await frame();
    const rows = await run(`(() => {
      const {cv} = actions.editor.h.dom();
      const box = s => cv.querySelector(s).getBoundingClientRect().toJSON();
      return ['.ed-batch-note','.ed-view-status','.ed-view-actions','.ed-view-dock'].map(box);
    })()`);
    assert.ok(rows[0].height>0 && rows[0].bottom+3<=rows[1].top && rows[1].bottom<rows[2].top);
    assert.ok(rows[3].left>=0 && rows[3].right<=390);
    // A wrapped lamp status changes the dock height without changing the work.
    // Refitting must not discard the just-completed frame and start it over.
    await run("window.fixtureLanguage = 'zh'");
    await select('lamp');
    await until('actions.editor.lamp?.stats.some(f => f.fine)', 1200);
    await frame();
    const revision = await run('actions.editor.revision');
    await run("actions.editor.h.dom().viewDock.style.paddingTop = '24px'");
    await frame();
    assert.equal(await run('actions.editor.revision'), revision);
    await until('actions.editor.lamp.phase === "ready"', 1200);
  }
  for (const [width, height] of dimensions) {
    const size = `${width}x${height}`;
    await viewport(width, height);
    await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/?size=${size}` });
    await until(`location.search === '?size=${size}' && typeof enter === 'function'`);
    for (const zoom of [1, .9, 1.1]) {
      await browserZoom(zoom);
      const label = size + ' at ' + zoom;
      await run('enter({ dropIn: true })');
      await until('document.querySelector(".cv canvas").width > 300 && actions.editor.palette');
      await run('document.fonts.ready');
      await measure(label + ' new');
      const entry = await run(`new Promise(resolve => {
        const cv = document.querySelector('.cv');
        const samples = [];
        const observer = new ResizeObserver(() => samples.push(measure()));
        observer.observe(cv);
        enter({ dropIn: true });
        cv.animate([{ bottom: '100px' }, { bottom: '290px' }, { bottom: '100px' }],
          { duration: 320 }).finished.then(() => { observer.disconnect(); resolve(samples); });
      })`);
      assert.ok(entry.length > 2, label);
      for (const [i, m] of entry.entries()) check(label + ' entering ' + i, m);
      await measure(label + ' settled');

      await run(`(async () => {
        const image = document.createElement('canvas'); image.width = image.height = 160;
        const g = image.getContext('2d');
        g.fillStyle = '#ddd'; g.fillRect(0, 0, 160, 160);
        g.fillStyle = '#344754'; g.fillRect(16, 26, 124, 96);
        g.fillStyle = '#c09e66'; g.beginPath(); g.arc(110, 65, 23, 0, 2 * Math.PI); g.fill();
        const file = new File([await new Promise(r => image.toBlob(r))], 'short-window.png', { type: 'image/png' });
        const data = new DataTransfer(); data.items.add(file);
        const input = document.querySelector('.f-img');
        input.files = data.files;
        input.dispatchEvent(new Event('change', { bubbles: true }));
      })()`);
      await until('actions.state().layers.length === 1');
      await run('(async () => { window.saved = await actions.projectText(); })()');
      for (const view of views) {
        await select(view);
        await measure(label + ' imported ' + view);
      }
      await run(`enter({ work: { id: 'fit-${zoom}', name: 'Short window DVD',
        media: 'dvd', updated_at: '2026-11-20', text: saved } })`);
      await until('actions.state().layers.length === 1');
      for (const view of views) {
        await select(view);
        await measure(label + ' existing ' + view);
      }
      if (shots && zoom === 1 && (width === 1918 || width === 1366)) {
        for (const theme of ['light', 'dark']) {
          await run(`document.documentElement.dataset.theme = '${theme}'`);
          for (const view of views) {
            await select(view);
            await frame();
            await shot(`${size}-${theme}-${view}`);
          }
        }
      }
    }
    await run(`for (let i = 0; i < 4; i++) dispatchEvent(new KeyboardEvent('keydown', { key: '+' }))`);
    await frame();
    const enlarged = await run('measure()');
    await viewport(width, height - 80);
    await frame();
    const resized = await run('measure()');
    assert.equal(resized.s, enlarged.s, size + ' preserves manual zoom');
    assert.ok(enlarged.disc.width > 1.5 * measurements.at(-1).disc.width, size + ' zoomed in');
    await run(`dispatchEvent(new KeyboardEvent('keydown', { key: '0' }))`);
    await measure(size + ' reset');
    if (width === 1918) {
      await viewport(width, height);
      await browserZoom(1);
      await run(`(() => {
        const work = JSON.parse(saved);
        work.cell = .005;
        enter({ work: { id: 'fine-grid', name: 'Fine-grid DVD',
          media: 'dvd', updated_at: '2026-11-20', text: JSON.stringify(work) } });
      })()`);
      await until('actions.state().cell === .005 && actions.state().layers.length === 1');
      await select('lamp');
      await measure(size + ' fine grid fit');
      await run(`(() => {
        const { canvas, surface } = actions.editor.h.dom();
        const { cx, cy, s } = actions.editor.h.view();
        const stage = surface.getBoundingClientRect();
        canvas.dispatchEvent(new WheelEvent('wheel', { ctrlKey: true, deltaY: -100 * Math.log(6.5 / s),
          clientX: stage.x + cx, clientY: stage.y + cy, cancelable: true }));
      })()`);
      await frame();
      const sample = await run('measure()');
      assert.equal(sample.zoom, '3%');
      assert.ok(sample.disc.top < sample.frame.top && sample.disc.bottom > sample.frame.bottom);
      if (shots) await shot(size + '-manual-3-percent-lamp');
      measurements.push({ name: size + ' manual fine grid', ...sample });
      await run(`dispatchEvent(new KeyboardEvent('keydown', { key: '0' }))`);
      await measure(size + ' fine grid reset');
      // A steady zoom scales the last painting under a sharp selection frame, then paints once it stops.
      for (const view of ['proj', 'burn', 'lamp']) {
        await run(`dispatchEvent(new KeyboardEvent('keydown', { key: '0' }))`);
        await run(`actions.state().tool = 'move'; actions.state().selected = actions.state().layers[0].id`);
        await select(view);
        await pause(200);                                              // the last zoom is over
        await frame();
        const seen = await run(`(async () => {
          const { canvas, frame, surface } = actions.editor.h.dom(), v = actions.editor.h.view();
          const stage = surface.getBoundingClientRect(), x = stage.x + v.cx, y = stage.y + v.cy;
          const next = () => new Promise(requestAnimationFrame);
          const step = async delta => {
            canvas.dispatchEvent(new WheelEvent('wheel', { ctrlKey: true, deltaY: delta, clientX: x, clientY: y, cancelable: true }));
            await next();
          };
          const copper = () => {                                         // the frame's own width, on screen
            const g = frame.getContext('2d'), L = actions.state().layers[0];
            const half = L.width / 2 * v.s, row = Math.round(v.cy + L.y * v.s);
            const left = Math.round((v.cx + L.x * v.s - half) * v.dpr);
            const line = g.getImageData(left - 6, Math.round(row * v.dpr) - 20, 12, 1).data;
            return Array.from({ length: 12 }, (_, i) => line[i * 4 + 3] > 40).filter(Boolean).length;
          };
          const clean = canvas.getContext('2d'), raw = clean.clearRect;
          let paints = 0;
          clean.clearRect = function (...args) { paints++; return raw.apply(this, args); };
          const scaled = [], widths = [];
          for (let i = 0; i < 12; i++) { await step(-5); scaled.push(!!canvas.style.transform); widths.push(copper()); }
          const during = paints, total = v.s;
          await new Promise(done => setTimeout(done, 260)); await next();
          const settled = { transform: canvas.style.transform, paints };
          for (let i = 0; i < 40; i++) await step(-5);                   // far enough to need a fresh painting on the way
          const refreshed = paints - settled.paints;
          await new Promise(done => setTimeout(done, 260)); await next();
          delete clean.clearRect;
          return { scaled, widths, during, settled, refreshed, total, hidden: frame.hidden, frame: frame.style.transform };
        })()`);
        assert.equal(seen.scaled[0], view === 'burn', view + ': the first step is painted, but for the burn view');
        assert.ok(seen.scaled.slice(2).every(Boolean), view + ': a steady zoom is scaled ' + JSON.stringify(seen));
        assert.ok(seen.during <= 2, view + ': no painting per step ' + seen.during);
        assert.ok(seen.widths.every(w => w >= 1 && w <= 3), view + ': the frame keeps its line width ' + seen.widths);
        assert.deepEqual([seen.settled.transform, seen.hidden, seen.frame], ['', false, '']);
        assert.ok(seen.settled.paints > seen.during, view + ': painted again after the zoom');
        assert.ok(seen.refreshed >= 2 && seen.refreshed <= 12, view + ': long zooms are refreshed ' + seen.refreshed);
      }
      await run(`dispatchEvent(new KeyboardEvent('keydown', { key: '0' }))`);
    }
  }
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ measurements: measurements.length, screenshots: shots ? 13 : 0 }));
} finally {
  if (phase) await writeFile(join(out, `fit-${phase}.json`), JSON.stringify({ measurements, errors }, null, 2));
  await stopBrowser(edge);
  server.close();
  assert.ok(profile.startsWith(out + sep));
  await rm(profile, { recursive: true, force: true, maxRetries: 6, retryDelay: 200 });
}
