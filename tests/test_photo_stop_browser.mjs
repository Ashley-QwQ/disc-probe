// Reading several photos stops when the first two fail: what the page says, retaking, reading on. Real service, real reader.
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {spawn} from 'node:child_process';

const base = process.env.PHOTO_STOP_TEST_ROOT ?? join(tmpdir(), 'discprobe-photo-stop'); mkdirSync(base, {recursive: true});
const dir = mkdtempSync(join(base, 'browser-')), shots = process.env.PHOTO_STOP_SHOTS ?? join(base, 'shots'); mkdirSync(shots, {recursive: true});
const delay = ms => new Promise(r => setTimeout(r, ms));
let server, browser, socket, seq = 0, output = ''; const pending = new Map(), checks = [];
const cdp = (method, params = {}) => new Promise((resolve, reject) => { const id = ++seq; pending.set(id, {resolve, reject}); socket.send(JSON.stringify({id, method, params})); });
async function evaluate(expression) { const r = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}); assert.ok(!r.exceptionDetails, JSON.stringify(r.exceptionDetails)); return r.result.value; }
async function until(expression, message) {
  const deadline = Date.now() + Number(process.env.BROWSER_WAIT_MS || 90000);
  while (Date.now() < deadline) { let ok = false; try { ok = await evaluate(expression); } catch {} if (ok) { checks.push(message); return; } await delay(50); }
  await shot('failed');
  throw Error(message + ': ' + JSON.stringify(await evaluate('({errors:window.psErrors,text:document.body.innerText.slice(0,3000)})')));
}
async function check(expression, message) {
  if (!await evaluate(expression)) { await shot('failed'); throw Error(message + ': ' + JSON.stringify(await evaluate('document.body.innerText.slice(0,2000)'))); }
  checks.push(message);
}
async function shot(name) {
  await evaluate('document.fonts.ready'); await delay(400);
  const r = await cdp('Page.captureScreenshot', {format: 'png'}); writeFileSync(join(shots, name + '.png'), Buffer.from(r.data, 'base64'));
}
// the same page in both themes and languages
async function look(name) {
  for (const theme of ['paper', 'dark']) { await evaluate(`document.documentElement.dataset.theme='${theme}'`); await shot(`${name}-${theme}-zh`); }
  await evaluate(`document.getElementById('lang').click()`);
  await until(`document.querySelector('.pc-status-head')&&!document.querySelector('.pc-status-head').textContent.startsWith('Reading')&&/Retake|more needed/.test(document.querySelector('.bar, body').innerText)`, `${name}: the same in English`);
  await shot(`${name}-dark-en`);
  await evaluate(`document.getElementById('lang').click();document.documentElement.dataset.theme='paper'`);
}
try {
  const lab = join(dir, 'root');
  server = spawn(process.env.PYTHON ?? 'python', ['-X', 'utf8', '-B', resolve('tests/photo_stop_web_fixture.py'), lab], {windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']});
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
  const get = path => fetch(origin + path).then(r => r.json()), query = `run=${ready.run}&burn_record=${ready.burn}`;
  const send = async n => { const r = await fetch(`${origin}/api/photos?${query}`, {method: 'POST', headers: {'Content-Type': 'image/png', 'X-Filename': `IMG_${n}.png`}, body: readFileSync(join(lab, 'shots', n + '.png'))}); assert.ok(r.ok, await r.clone().text()); return (await r.json()).id; };
  const unread = async () => (await get(`/api/photos?${query}`)).photos.filter(p => p.status === 'not_read').map(p => p.id);
  const reads = async () => (await get('/api/state?media=dvd')).jobs.filter(j => j.action === 'photo').length;
  const head = `document.querySelector('.pc-status-head')?.textContent`, next = `document.getElementById('next-text').textContent`, rest = `document.querySelector('.pc-read-rest')`;
  async function openPhotos() {
    await cdp('Page.navigate', {url: origin + '/home/?' + Date.now() + '#/library'});
    await until(`document.documentElement.dataset.navigation==='ready'&&document.getElementById('library-check-photo')&&!document.getElementById('library-check-photo').hidden`, 'the library offers the photo step');
    await evaluate(`document.getElementById('library-check-photo').click()`);
    await until(`document.getElementById('photo-burns')&&!document.getElementById('next').disabled`, 'the check disc is listed');
    await evaluate(`document.getElementById('next').click()`);
    await until(`!!document.querySelector('.pc-status-head')`, 'the photo page is open');
  }

  // five photos at once, none readable
  for (let n = 0; n < 5; n++) await send(n);
  await openPhotos();
  await until(`${head}==='2 张都没读出来，先停下了'`, 'it stops after two');
  assert.equal((await unread()).length, 3);
  await check(`${next}==='重拍'&&!document.getElementById('next').disabled`, 'retaking is the main button');
  await check(`!${rest}.hidden&&${rest}.textContent==='继续读剩下的 3 张'`, 'reading on is the other choice');
  // ids are random, so which two were read is too
  const {reasonOf} = await import('../discprobe/web/home/photowords.mjs');
  const told = (await get(`/api/photos?${query}`)).photos.filter(p => p.status !== 'not_read').map(p => reasonOf(p).why.zh);
  assert.equal(told.length, 2);
  await check(`${JSON.stringify(told)}.includes(document.querySelector('.pc-status-tip').textContent)`, 'the commonest reason says how to shoot');
  await until(`document.querySelectorAll('.pc-thumb-badge[data-stage="unread"]').length===3&&document.querySelectorAll('.pc-thumb-badge[data-stage="retake"]').length===2`, 'only the two that were read ask for a retake');
  const pick = stage => until(`(b=>b&&(b.click(),true))(document.querySelector('.pc-thumb-badge[data-stage="${stage}"]')?.closest('button'))`, `a photo marked ${stage} is chosen`);
  await pick('unread');
  await until(`document.querySelector('.pc-photo-name').textContent.endsWith('还没读')`, 'an unread photo says so');
  await check(`document.querySelector('.pc-advanced').hidden`, 'and cannot be corrected by hand');
  await check(`(e=>e.scrollWidth<=e.clientWidth)(document.getElementById('cal'))`, 'several photos do not make the paper scroll sideways');
  await look('stopped');
  await pick('retake');
  await until(`!document.querySelector('.pc-advanced').hidden`, 'a photo that was read and refused still can');

  // coming back shows the stop again and reads nothing by itself
  const before = await reads();
  await openPhotos();
  await until(`${head}==='2 张都没读出来，先停下了'&&${next}==='重拍'`, 'the stop is still there after a reload');
  await delay(4000);
  assert.equal(await reads(), before, 'a reload starts no read');

  // a retake is read before the photos left over
  await evaluate(`document.getElementById('next').click()`);
  await until(`${head}==='等新照片'`, 'it waits for the new photo');
  await shot('retaking-paper-zh');
  const left = await unread(), retaken = await send(5);
  await until(`${rest}.textContent==='继续读剩下的 2 张'&&!${rest}.hidden`, 'the new photo was read, then one more');
  const now = await unread();
  assert.ok(!now.includes(retaken) && now.every(id => left.includes(id)) && now.length === 2, JSON.stringify({left, retaken, now}));

  // the phone's own list
  const desk = socket;
  {
    const target = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(origin + ready.phone)}`, {method: 'PUT'}).then(r => r.json());
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
    socket.onmessage = desk.onmessage;
    await cdp('Emulation.setDeviceMetricsOverride', {width: 390, height: 844, deviceScaleFactor: 2, mobile: true});
    await until(`document.querySelectorAll('#sent [data-stage="unread"]').length===2`, 'the phone lists them as not read yet');
    await check(`![...document.querySelectorAll('#sent [data-stage="unread"]')].some(x=>x.querySelector('button'))`, 'without asking to retake them');
    await evaluate(`document.querySelector('#sent [data-stage="unread"]').scrollIntoView({block:'center'})`);
    await shot('phone');
    socket.close(); socket = desk;
    await fetch(`http://127.0.0.1:${port}/json/close/${target.id}`);
  }

  await evaluate(`${rest}.click()`);
  await until(`${rest}.hidden&&${head}==='还差 2 张'`, 'reading on reads them all');
  assert.equal((await unread()).length, 0);
  await check(`!document.querySelector('.pc-thumb-badge[data-stage="unread"]')`, 'none is left unread');
  await look('read-on');
  assert.deepEqual(await evaluate('psErrors'), []);
  console.log(`PASS: photo reading stops early; ${checks.length} checks; ${shots}`);
} finally {
  socket?.close(); stopBrowser(browser); server?.kill(); await delay(300);
  try { removeProfile?.(dir); } catch {}
}
