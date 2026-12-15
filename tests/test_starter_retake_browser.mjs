// A starter preset's check disc: from the disc library straight back to its photos. Real service, no drive.
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {spawn} from 'node:child_process';

const base = process.env.STARTER_RETAKE_TEST_ROOT ?? join(tmpdir(), 'discprobe-starter-retake'); mkdirSync(base, {recursive: true});
const dir = mkdtempSync(join(base, 'browser-')), shots = process.env.STARTER_RETAKE_SHOTS ?? join(base, 'shots'); mkdirSync(shots, {recursive: true});
const delay = ms => new Promise(r => setTimeout(r, ms));
let server, browser, socket, seq = 0, output = ''; const pending = new Map(), checks = [];
const cdp = (method, params = {}) => new Promise((resolve, reject) => { const id = ++seq; pending.set(id, {resolve, reject}); socket.send(JSON.stringify({id, method, params})); });
async function evaluate(expression) { const r = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}); assert.ok(!r.exceptionDetails, JSON.stringify(r.exceptionDetails)); return r.result.value; }
async function until(expression, message) {
  const deadline = Date.now() + Number(process.env.BROWSER_WAIT_MS || 90000);
  while (Date.now() < deadline) { let ok = false; try { ok = await evaluate(expression); } catch {} if (ok) { checks.push(message); return; } await delay(50); }
  await shot('failed');
  throw Error(message + ': ' + JSON.stringify(await evaluate('({errors:window.psErrors,text:document.body.innerText.slice(0,3000),details:document.querySelector("#cal details")?.textContent})')));
}
async function check(expression, message) {
  if (!await evaluate(expression)) { await shot('failed'); throw Error(message + ': ' + JSON.stringify(await evaluate('document.body.innerText.slice(0,2000)'))); }
  checks.push(message);
}
async function shot(name) {
  await evaluate('document.fonts.ready'); await delay(400);
  const r = await cdp('Page.captureScreenshot', {format: 'png'}); writeFileSync(join(shots, name + '.png'), Buffer.from(r.data, 'base64'));
}
try {
  const lab = join(dir, 'root');
  server = spawn(process.env.PYTHON ?? 'python', ['-X', 'utf8', '-B', resolve('tests/starter_retake_web_fixture.py'), lab], {windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']});
  server.stdout.on('data', b => output += b); server.stderr.on('data', b => output += b);
  let ready; for (let i = 0; i < 900 && !ready; i++) { try { ready = JSON.parse(readFileSync(join(lab, 'ready.json'), 'utf8')); } catch {} if (!ready) await delay(100); }
  assert.ok(ready, output);
  const origin = `http://127.0.0.1:${ready.port}`;
  browser = launchBrowser(selectBrowser(), join(dir, 'profile'), ['--mute-audio', '--remote-debugging-port=0', 'about:blank'], {disableGpu: true, windowsHide: true, stdio: 'ignore'});
  let port; for (let i = 0; i < 100 && !port; i++) { try { port = readFileSync(devToolsPortFile(browser), 'utf8').split(/\r?\n/)[0]; } catch {} if (!port) await delay(100); }
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  socket.onmessage = ({data}) => { const m = JSON.parse(data), p = pending.get(m.id); if (p) { pending.delete(m.id); m.error ? p.reject(Error(JSON.stringify(m.error))) : p.resolve(m.result); } };
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', {width: 1280, height: 720, deviceScaleFactor: 1, mobile: false});
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `if(location.pathname.startsWith('/home')){localStorage.setItem('dp-lang','zh');localStorage.setItem('dp-theme','paper');}window.psErrors=[];
    addEventListener('error',e=>psErrors.push(e.message));addEventListener('unhandledrejection',e=>psErrors.push(String(e.reason?.stack??e.reason)));`});
  const get = path => fetch(origin + path).then(r => r.json());
  const send = async (run, n) => { const r = await fetch(`${origin}/api/photos?run=${run}`, {method: 'POST', headers: {'Content-Type': 'image/png', 'X-Filename': `IMG_${n}.png`}, body: readFileSync(join(lab, 'shots', n + '.png'))}); assert.ok(r.ok, await r.clone().text()); };
  const reads = async () => (await get('/api/state?media=dvd')).jobs.filter(j => j.action === 'photo').length;
  const head = `document.querySelector('.pc-status-head')?.textContent`, number = `document.querySelector('.pc-disc-id input')`;
  const thumbs = `document.querySelectorAll('.pc-thumb-badge').length`;
  async function choose(run) {
    await until(`document.documentElement.dataset.navigation==='ready'&&document.querySelector('.shelf-batch')`, 'the library is open');
    const at = (await get('/api/state?media=dvd')).catalogue.dvd.findIndex(row => row.id === 'starter:' + run);
    assert.ok(at >= 0, 'the library lists the disc');
    await evaluate(`document.querySelector('.shelf-batch[data-index="${at}"]').click()`);
    await until(`document.querySelector('.shelf-batch[data-index="${at}"]').getAttribute('aria-current')==='true'&&!document.getElementById('library-check-photo').hidden`, 'the disc offers its photos');
  }
  // back where it was opened: the same disc, with its photos one click away
  const returned = async (run, message) => {
    const at = (await get('/api/state?media=dvd')).catalogue.dvd.findIndex(row => row.id === 'starter:' + run);
    await until(`document.documentElement.dataset.home==='library'&&!document.documentElement.dataset.mode&&document.querySelector('.shelf-batch[aria-current]')?.dataset.index==='${at}'&&!document.getElementById('library-check-photo').hidden`, message);
  };
  const library = () => cdp('Page.navigate', {url: origin + '/home/?' + Date.now() + '#/library'});
  const photos = () => evaluate(`document.getElementById('library-check-photo').click()`);

  // the disc whose photos agreed: its batch is in use, and a picture came out wrong
  const good = ready.good;
  await library(); await choose(good.run); await photos();
  await until(`${head}==='可以采用了'&&${thumbs}===2`, 'one click opens its photo page, with the photos taken before');
  await check(`${number}.value===${JSON.stringify(good.disc)}&&${number}.readOnly`, 'under the number of the burned disc');
  await check(`!document.getElementById('photo-burn-manual')&&![...document.querySelectorAll('button')].some(b=>b.textContent==='改用测量盘')`, 'without the first-time choices');
  assert.equal(await reads(), 0, 'opening reads nothing again');
  await shot('adopted');
  await cdp('Page.reload');
  await until(`${head}==='可以采用了'&&${thumbs}===2&&${number}.value===${JSON.stringify(good.disc)}`, 'a reload keeps the page');
  await send(good.run, 4);
  await until(`!document.getElementById('job').hidden&&document.getElementById('job-cancel').textContent==='停止'`, 'the photo is being read');
  await cdp('Emulation.setDeviceMetricsOverride', {width: 390, height: 844, deviceScaleFactor: 1, mobile: false});
  await check(`(()=>{const stop=document.getElementById('job-cancel').getBoundingClientRect(),next=document.getElementById('next').getBoundingClientRect();
    return stop.width>=44&&stop.right<=innerWidth&&(!next.width||next.left>=stop.right||next.right<=stop.left)})()`, 'on a narrow window Stop and the next button do not overlap');
  await shot('reading-390');
  await cdp('Emulation.setDeviceMetricsOverride', {width: 1280, height: 720, deviceScaleFactor: 1, mobile: false});
  await until(`${thumbs}===3&&/^可以采用了/.test(${head})&&!document.getElementById('next').disabled`, 'a photo added now is read with the others');
  assert.equal(await reads(), 1);
  await evaluate(`document.getElementById('next').click()`);
  await returned(good.run, 'using the result leads back to the disc in the library');
  assert.equal((await get(`/api/photos?run=${good.run}`)).application.written, true);
  await photos();
  await until(`${thumbs}===3`, 'and in again');
  await evaluate(`document.getElementById('back').click()`);
  await returned(good.run, 'Back returns to the disc, not to a new measurement');

  // the disc whose photos could not be read: not usable, but not lost either
  const bad = ready.bad;
  await library(); await choose(bad.run);
  await check(`document.getElementById('status').textContent==='检查盘的照片没通过'&&document.getElementById('library-check').hidden&&document.getElementById('library-design').hidden`, 'the library says its photos did not pass');
  await shot('failed-library');
  await photos();
  await until(`${head}==='还差 2 张'&&${thumbs}===2&&${number}.value===${JSON.stringify(bad.disc)}`, 'its photo page opens with the old photos');
  await shot('failed-photos');
  await send(bad.run, 5);
  await until(`${thumbs}===3&&document.querySelectorAll('.pc-thumb-badge[data-stage="retake"]').length===3&&document.getElementById('job').hidden`, 'a third unreadable photo is read');
  await check(`document.documentElement.dataset.mode==='cal'&&${number}?.value===${JSON.stringify(bad.disc)}`, 'and the page stays on this disc');
  await evaluate(`document.getElementById('back').click()`);
  await returned(bad.run, 'the disc can be opened again later');
  assert.deepEqual(await evaluate('psErrors'), []);
  console.log(`PASS: a starter check disc is reachable from the library; ${checks.length} checks; ${shots}`);
} finally {
  socket?.close(); stopBrowser(browser); server?.kill(); await delay(300);
  try { removeProfile?.(dir); } catch {}
}
