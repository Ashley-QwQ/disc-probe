// The grating card page end to end, through Disc Lab (a virtual drive): new work -> grating card -> two pictures ->
// the real `gratingcard` job (about 2.5 minutes, a 4 GB ISO in the temporary workspace) -> reload while it runs ->
// the file and its viewing guide -> the burn page. Nothing is burned. Put TEMP on a drive with 5 GB free.
// GRATING_SHOTS=<folder> keeps screenshots (paper and night).
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {execFileSync, spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {delimiter, dirname, join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {fileURLToPath} from 'node:url';

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const temp = await mkdtemp(join(tmpdir(), 'grating-page-'));
const shots = process.env.GRATING_SHOTS;
if (shots) await mkdir(shots, {recursive: true});
const python = process.env.PYTHON ?? 'python';
const chosen = selectBrowser({legacy: ['KIT_TEST_BROWSER']});
const profile = join(temp, 'browser');

async function waitFor(probe, name, ms = 40000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const value = await probe();
    if (value) return value;
    await delay(100);
  }
  throw Error(name);
}
let socket, seq = 0, browser;
const pending = new Map();
function cdp(method, params = {}) {
  const id = ++seq;
  const result = new Promise((ok, fail) => pending.set(id, {resolve: ok, reject: fail}));
  socket.send(JSON.stringify({id, method, params}));
  return result;
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description ?? result.exceptionDetails?.text);
  return result.result.value;
}
async function until(expression, name, ms) {
  // a page still loading has no document yet: not ready, not an error
  try { return await waitFor(() => evaluate(`(() => { try { return (${expression}); } catch { return false; } })()`), name, ms); }
  catch (error) {
    const state = await evaluate(`({mode: document.documentElement.dataset.mode, errors: window.gcErrors,
      next: document.getElementById("next-text")?.textContent, why: document.getElementById("next-why")?.textContent,
      text: document.querySelector(".gc-sheet")?.innerText.slice(-800)})`).catch(() => null);
    throw Error(name + ': ' + JSON.stringify(state), {cause: error});
  }
}
const viewport = (width, height) => cdp('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false});
async function capture(name) {
  if (!shots) return;
  await evaluate('document.fonts.ready');
  await delay(300);
  const result = await cdp('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
  await writeFile(join(shots, name + '.png'), Buffer.from(result.data, 'base64'));
}
async function open(url, {theme, lang, batch}) {
  await cdp('Page.navigate', {url: 'about:blank'});
  const {identifier} = await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `
    localStorage.setItem('dp-theme', ${JSON.stringify(theme)});
    localStorage.setItem('dp-lang', ${JSON.stringify(lang)});
    ${batch ? `localStorage.setItem('dp-batch', ${JSON.stringify(batch)});` : ''}
    localStorage.setItem('dp-disc-kind', '["dvd","-R"]');
    window.gcErrors = [];
    addEventListener('error', event => gcErrors.push(event.message));
    addEventListener('unhandledrejection', event => gcErrors.push(String(event.reason)));`});
  const nav = await cdp('Page.navigate', {url});
  assert.equal(nav.errorText, undefined);
  return identifier;
}
async function picture(path, draw) {
  // two pictures with transparent backgrounds, drawn by the browser itself
  const data = await evaluate(`(() => { const c = document.createElement('canvas'); c.width = c.height = 240;
    const g = c.getContext('2d'); ${draw}; return c.toDataURL('image/png').split(',')[1]; })()`);
  await writeFile(path, Buffer.from(data, 'base64'));
}

let server;
try {
  browser = launchBrowser(chosen, profile, ['--mute-audio', '--disable-component-update', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu: true, windowsHide: true, stdio: 'ignore', env: {...process.env, TEMP: temp, TMP: temp}});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0],
    'Browser did not start');
  const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data), reply = pending.get(message.id);
    if (!reply) return;
    pending.delete(message.id);
    if (message.error) reply.reject(Error(JSON.stringify(message.error))); else reply.resolve(message.result);
  };
  await cdp('Page.enable'); await cdp('DOM.enable');
  await viewport(1440, 900);
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});

  // Disc Lab: one drive holding a blank RITEKF1 DVD-R, and that batch measured (tests/newplan_lab_fixture.py)
  const root = join(temp, 'lab'), localTemp = join(root, 'tmp');
  execFileSync(python, ['-B', '-X', 'utf8', 'tests/newplan_lab_fixture.py', root, 'blank'],
    {cwd: repo, env: {...process.env, TEMP: temp, TMP: temp}, windowsHide: true});
  const batch = JSON.parse(await readFile(join(root, 'history.json'), 'utf8'));
  await mkdir(localTemp);
  server = spawn(python, ['-B', '-X', 'utf8', '-m', 'discprobe', 'webui', '--new-instance', '--local-only', '--port', '0'], {
    cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
    env: {...process.env, TEMP: localTemp, TMP: localTemp, DISCPROBE_HOME: root, DISCPROBE_DISCLAB: root, DISCLAB_ROOT: repo,
      DISC_PROBE_NO_DRIVES: '0', PYTHONPATH: [join(repo, 'disclab', 'boot'), repo].join(delimiter),
      PYTHONIOENCODING: 'utf-8', DISCPROBE_PLAIN: '1'}});
  let stdout = '', stderr = '';
  server.stdout.on('data', d => stdout += d); server.stderr.on('data', d => stderr += d);
  const url = await waitFor(() => {
    if (server.exitCode !== null) throw Error(stderr);
    return stdout.match(/http:\/\/127\.0\.0\.1:\d+\/home\/\?token=[\w-]+/)?.[0];
  }, 'Lab server did not answer');

  let setup = await open(url, {theme: 'light', lang: 'zh', batch});
  await until(`document.documentElement.dataset.navigation === "ready" && document.getElementById("next")?.disabled === false`, 'lobby');
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "newplan" && /空白盘/.test(document.querySelector(".np-disc-help")?.textContent)`, 'new work page');

  // DVD: the choice is there; picking the grating card changes Next
  assert.equal(await evaluate(`document.querySelector(".np-what").hidden`), false);
  assert.match(await evaluate(`document.getElementById("next-text").textContent`), /放进图片/);
  await evaluate(`document.querySelector('.np-what-key[data-what="grating"]').click()`);
  assert.match(await evaluate(`document.getElementById("next-text").textContent`), /选图和角度/);
  assert.equal(await evaluate(`document.querySelector('.np-what-key[data-what="grating"]').getAttribute("aria-checked")`), 'true');
  await capture('newplan-choice-paper-zh');
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "grating" && !document.querySelector(".gc").hidden`, 'grating page');
  assert.match(await evaluate(`document.querySelector(".gc-geo").textContent`), /几何/);
  assert.equal(await evaluate('document.getElementById("next").disabled'), true);         // no pictures yet
  assert.match(await evaluate('document.getElementById("next-why").textContent'), /两到三张图/);

  // two pictures through the file input
  const sun = join(temp, 'sun.png'), moon = join(temp, 'moon.png');
  await picture(sun, "g.fillStyle = '#f2b632'; g.beginPath(); g.arc(120, 120, 90, 0, 7); g.fill()");
  await picture(moon, "g.fillStyle = '#5b7bd6'; g.beginPath(); g.arc(120, 120, 90, 0, 7); g.fill(); g.globalCompositeOperation = 'destination-out'; g.beginPath(); g.arc(160, 95, 80, 0, 7); g.fill()");
  const {root: dom} = await cdp('DOM.getDocument');
  const {nodeId} = await cdp('DOM.querySelector', {nodeId: dom.nodeId, selector: '.gc-file'});
  await cdp('DOM.setFileInputFiles', {nodeId, files: [sun, moon]});
  await until(`document.querySelectorAll(".gc-list li[data-i]").length === 2 && document.getElementById("next").disabled === false`, 'two pictures');
  assert.deepEqual(await evaluate(`[...document.querySelectorAll(".gc-angle")].map(i => i.value)`), ['0', '6']);
  assert.match(await evaluate('document.getElementById("next-text").textContent'), /生成镜像/);
  assert.match(await evaluate(`document.querySelector(".gc-space").textContent`), /4\.0 GB/);
  for (const [i, word] of [[0, '太阳'], [1, '月亮']]) await evaluate(`(() => { const input = document.querySelectorAll(".gc-see")[${i}];
    input.focus(); input.value = ${JSON.stringify(word)}; input.dispatchEvent(new Event("input", {bubbles: true})); })()`);
  assert.deepEqual(await evaluate(`[...document.querySelectorAll(".gc-see")].map(i => i.value)`), ['太阳', '月亮']);
  await capture('grating-pictures-paper-zh');

  // make it; once the core reports progress, close the page (a reload) and come back
  await evaluate('document.getElementById("next").click()');
  await until(`!document.querySelector(".gc-progress").hidden && /正在生成/.test(document.getElementById("next-text").textContent)`, 'making');
  await until(`(document.querySelector(".gc-bar")?.getAttribute("aria-valuenow") ?? 0) > 0`, 'progress from the core', 240000);
  await capture('grating-making-paper-zh');
  const jobs = await fetch(new URL('/api/state', url)).then(r => r.json()).then(s => s.jobs.filter(j => j.action === 'gratingcard'));
  assert.equal(jobs.length, 1); assert.equal(jobs[0].exit, null);
  await cdp('Page.removeScriptToEvaluateOnNewDocument', {identifier: setup});
  setup = await open(new URL('#/grating', url).href, {theme: 'dark', lang: 'zh'});
  await until(`document.documentElement.dataset.mode === "grating" && (!document.querySelector(".gc-progress").hidden || !document.querySelector(".gc-result").hidden)`, 'rejoined after reload');
  await until(`!document.querySelector(".gc-result").hidden`, 'file made', 420000);
  assert.match(await evaluate('document.getElementById("next-text").textContent'), /刻录/);
  assert.match(await evaluate(`document.querySelector(".gc-path").textContent`), /^iso\/.*-grating-.*\.iso · 4\.0 GB$/);
  const guide = await evaluate(`document.querySelector(".gc-guide").innerText`);
  assert.match(guide, /太阳/); assert.match(guide, /月亮/); assert.match(guide, /\+6°/);
  assert.equal(await evaluate(`document.querySelectorAll(".gc-list li[data-i]").length`), 2);
  await capture('grating-ready-night-zh');
  const done = await fetch(new URL('/api/state', url)).then(r => r.json()).then(s => s.jobs.find(j => j.action === 'gratingcard'));
  assert.equal(done.exit, 0);

  // to the burn page with that file; nothing is pressed there
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "burn"`, 'burn page', 60000);
  await delay(1500);
  assert.match(await evaluate('document.getElementById("back").textContent'), /返回光栅卡/);
  await capture('grating-burn-night-zh');
  // Back: the same card, its file still there
  await evaluate('document.getElementById("back").click()');
  await until(`document.documentElement.dataset.mode === "grating" && !document.querySelector(".gc-result").hidden`, 'back to the card', 60000);
  assert.match(await evaluate('document.getElementById("next-text").textContent'), /刻录/);
  // the words stay on the paper: nothing of the sheet scrolls above the paper's top edge
  assert.equal(await evaluate(`(() => { const s = document.querySelector(".gc-scroll"), r = s.getBoundingClientRect();
    return getComputedStyle(s).overflowY === "auto" && r.top >= document.querySelector(".gc-sheet").getBoundingClientRect().top; })()`), true);
  assert.deepEqual(await evaluate('window.gcErrors'), []);
  console.log('PASS grating card page: choice, pictures, job with reload, viewing guide, burn page');
} finally {
  if (server && server.exitCode === null) { const closed = once(server, 'exit'); server.kill(); await closed; }
  await stopBrowser(browser, socket);
  await rm(temp, {recursive: true, force: true, maxRetries: 8, retryDelay: 300});
}
