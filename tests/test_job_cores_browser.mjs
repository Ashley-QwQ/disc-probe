// The "Cores to use" setting on the real home page: shown only where it means something, kept, and reset.
// Static answers stand in for the core; no server, drive or job runs.
import assert from 'node:assert/strict';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as wait} from 'node:timers/promises';
import {devToolsPort, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const shots = process.env.JOB_CORES_SHOTS;
const manifest = JSON.parse(await readFile(new URL('../discprobe/web/gui.json', import.meta.url), 'utf8'));
const all = [...manifest.required_capabilities, ...manifest.optional_capabilities];
const json = value => ['application/json', JSON.stringify(value)];
const routes = new Map([
  ['/api/state', json({version:'1.0.0', platform:'win32', catalogue:{dvd:[], cd:[], bd:[]}, jobs:[], drives:[]})],
  ['/api/events', ['text/event-stream', 'retry: 30000\n\n']], ['/api/works', json([])],
  ['/api/community', json({feed:[], count:0})], ['/api/presets', json({presets:[]})],
]);
const core = (job_cores, capabilities = all) => routes.set('/api/version', json({api_version:'1.6', capabilities, ...(job_cores ? {job_cores} : {})}));
core({max:12, photo:4, image:6});
const site = await serveBrowserFixture(routes);
const profile = await mkdtemp(join(tmpdir(), 'discprobe-job-cores-'));
const browser = launchBrowser(selectBrowser(), profile, ['--mute-audio', '--remote-debugging-port=0',
  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', 'about:blank'], {disableGpu:true, windowsHide:true, stdio:'ignore'});
let socket, id = 0;
const pending = new Map();
const cdp = (method, params = {}) => new Promise((ok, no) => { pending.set(++id, [ok, no]); socket.send(JSON.stringify({id, method, params})); });
async function js(expression) {
  const r = await cdp('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
  assert.ok(!r.exceptionDetails, JSON.stringify(r.exceptionDetails)); return r.result.value;
}
async function until(expression) {
  const end = Date.now() + Number(process.env.BROWSER_WAIT_MS || 30000);
  for (;;) { try { if (await js(expression)) return; } catch {} if (Date.now() > end) assert.fail('Timed out: ' + expression); await wait(50); }
}
const press = async (key, code) => { for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', {type, key, code:key, windowsVirtualKeyCode:code}); };
async function open(width, height, lang, theme) {
  await cdp('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor:1, mobile:false});
  const {identifier} = await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`localStorage.setItem('dp-lang','${lang}');localStorage.setItem('dp-theme','${theme}');window.errors=[];addEventListener('error',e=>errors.push(e.message));addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));`});
  await cdp('Page.navigate', {url:`${site.origin}/home/index.html`});
  await until(`document.documentElement.dataset.navigation==='ready' && Array.isArray(window.errors)`);
  await cdp('Page.removeScriptToEvaluateOnNewDocument', {identifier});
  await js(`document.getElementById('settings').click()`);
  await until(`!document.getElementById('set-menu').hidden`);
}
async function shot(name) {
  if (!shots) return;
  await js('document.fonts.ready'); await wait(200);
  await writeFile(join(shots, name + '.png'), Buffer.from((await cdp('Page.captureScreenshot', {format:'png'})).data, 'base64'));
}
const row = `document.getElementById('set-cores')`, part = name => `${row}.querySelector('[data-cores="${name}"]')`;
try {
  const port = await devToolsPort(browser);
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((ok, no) => { socket.onopen = ok; socket.onerror = no; });
  socket.onmessage = ({data}) => { const m = JSON.parse(data), p = pending.get(m.id); if (p) { pending.delete(m.id); m.error ? p[1](Error(m.error.message)) : p[0](m.result); } };
  await cdp('Page.enable');

  await open(1280, 720, 'zh', 'light');
  assert.equal(await js(`${part('value')}.textContent`), '自动（推荐）');
  assert.equal(await js(`${part('slider')}.max`), '12');
  await js(`${part('slider')}.focus()`);
  for (let n = 0; n < 8; n++) await press('ArrowRight', 39);
  assert.deepEqual(await js(`[${part('value')}.textContent, localStorage.getItem('dp-cores'), ${part('slider')}.getAttribute('aria-valuetext')]`), ['8 个', '8', '8 个']);
  assert.match(await js(`${part('next')}.textContent`), /下一次开始用/);
  await open(1280, 720, 'en', 'dark');                       // kept over a reload, and in the other language
  assert.equal(await js(`${part('value')}.textContent`), '8');
  await js(`${part('reset')}.click()`);
  assert.deepEqual(await js(`[${part('value')}.textContent, localStorage.getItem('dp-cores'), ${part('slider')}.value, document.activeElement.id]`),
    ['Automatic (recommended)', null, '0', 'set-cores-slider']);

  for (const [width, height] of [[1280, 720], [1024, 640], [768, 1024], [390, 844]]) for (const lang of ['zh', 'en']) {
    await open(width, height, lang, width === 1024 || width === 390 ? 'dark' : 'light');
    await js(`(()=>{const s=${part('slider')};s.value=9;s.dispatchEvent(new Event('input',{bubbles:true}))})()`);
    const box = await js(`(()=>{const m=document.getElementById('set-menu'),r=m.getBoundingClientRect();return {left:r.left,right:r.right,bottom:r.bottom,wide:m.scrollWidth-m.clientWidth,tall:m.scrollHeight-m.clientHeight}})()`);
    assert.ok(box.left >= 0 && box.right <= width && box.bottom <= height && box.wide <= 0, JSON.stringify({width, height, lang, box}));
    await shot(`settings-${width}x${height}-${lang}`);
    assert.deepEqual(await js('errors'), []);
  }

  // Nothing to choose: an older core, and a computer with one core.
  for (const answer of [() => core(null, all.filter(c => c !== 'job-cores')), () => core({max:1, photo:1, image:1})]) {
    answer();
    await open(1280, 720, 'zh', 'light');
    assert.deepEqual(await js(`[getComputedStyle(${row}).display, document.querySelectorAll('.cores-entry').length]`), ['none', 0]);
    assert.deepEqual(await js('errors'), []);
  }
  await shot('settings-single-core');
  console.log('PASS: cores setting: automatic, keyboard, kept, reset, four sizes, two languages, hidden on older or single-core');
} finally {
  await stopBrowser(browser, socket);
  await site.close();
  await removeProfile(profile, tmpdir());
}
