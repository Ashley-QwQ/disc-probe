// Cleared images and an angle correction that did not pass, on the real pages against a real service (no drive).
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {spawn} from 'node:child_process';

const base = process.env.ISO_RECIPES_TEST_ROOT ?? join(tmpdir(), 'discprobe-iso-recipes'); mkdirSync(base, {recursive: true});
const dir = mkdtempSync(join(base, 'browser-')), shots = process.env.ISO_RECIPES_SHOTS ?? join(base, 'shots'); mkdirSync(shots, {recursive: true});
const delay = ms => new Promise(r => setTimeout(r, ms));
let server, browser, socket, seq = 0, output = ''; const pending = new Map(), checks = [];
const cdp = (method, params = {}) => new Promise((resolve, reject) => { const id = ++seq; pending.set(id, {resolve, reject}); socket.send(JSON.stringify({id, method, params})); });
async function evaluate(expression) { const r = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}); assert.ok(!r.exceptionDetails, JSON.stringify(r.exceptionDetails)); return r.result.value; }
async function until(expression, message) {
  const deadline = Date.now() + Number(process.env.BROWSER_WAIT_MS || 60000);
  while (Date.now() < deadline) { let ok = false; try { ok = await evaluate(expression); } catch {} if (ok) { checks.push(message); return; } await delay(50); }
  await shot('failed');
  throw Error(message + ': ' + JSON.stringify(await evaluate('({errors:window.irErrors,text:document.body.innerText.slice(0,3000)})')));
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
  await evaluate(`document.getElementById('lang').click()`); await shot(`${name}-dark-en`);
  await evaluate(`document.getElementById('lang').click();document.documentElement.dataset.theme='paper'`);
}
try {
  const lab = join(dir, 'root');
  server = spawn(process.env.PYTHON ?? 'python', ['-X', 'utf8', '-B', resolve('tests/iso_recipes_web_fixture.py'), lab], {windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']});
  server.stdout.on('data', b => output += b); server.stderr.on('data', b => output += b);
  let ready; for (let i = 0; i < 900 && !ready; i++) { try { ready = JSON.parse(readFileSync(join(lab, 'ready.json'), 'utf8')); } catch {} if (!ready) await delay(100); }
  assert.ok(ready, output);
  if (process.platform !== 'win32') { console.log('SKIP: the core clears images on Windows only'); process.exit(0); }
  assert.equal(ready.cleanup.count, 1);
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
  // Delay only what would be over before it can be seen, and replay one finished image job as if it were still running.
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `localStorage.setItem('dp-lang','zh');localStorage.setItem('dp-theme','paper');window.irErrors=[];
    addEventListener('error',e=>irErrors.push(e.message));addEventListener('unhandledrejection',e=>irErrors.push(String(e.reason?.stack??e.reason)));
    {const f=window.fetch;window.irSlow=0;window.irRunning=null;window.fetch=async(u,q)=>{const s=String(u?.url??u);
      if(irRunning&&s.includes('/api/image-job?work=')){const job=irRunning;irRunning=null;return new Response(JSON.stringify({phase:'making',job,fraction:.6,started_at:Date.now()/1000-20}),{headers:{'Content-Type':'application/json'}});}
      if(irSlow&&s.includes('/api/iso-regenerate')){const r=await f(u,q);await new Promise(r=>setTimeout(r,irSlow));return r;}
      return f(u,q);};}`});

  // ---- the work's burn records
  await cdp('Page.navigate', {url: origin + '/home/#/pastworks'});
  await until(`!!document.querySelector('.pw-cell[data-id="${ready.work}"]')`, 'the work is listed');
  await evaluate(`document.querySelector('.pw-cell[data-id="${ready.work}"]').click()`);
  const row = n => `document.querySelectorAll('.pw-d-remake')[${n}]`;
  const names = await evaluate(`new Promise(async r=>{for(let i=0;i<200;i++){if(document.querySelectorAll('.pw-d-remake button').length===2)break;await new Promise(r=>setTimeout(r,50));}r([...document.querySelectorAll('.pw-d-remake')].map(x=>x.dataset.iso.split(/[\\\\/]/).pop()))})`);
  const keep = names.indexOf('keepsake.iso'), other = names.indexOf('other.iso');
  assert.ok(keep >= 0 && other >= 0, JSON.stringify(names));
  await check(`[${row(keep)},${row(other)}].every(x=>x.textContent.startsWith('这份镜像已清理，可以重新生成。')&&!x.hidden)`, 'both cleared images are said as cleared');
  await check(`!/丢失|找不到|出错|没有通过自检/.test(document.querySelector('.pw-focus').innerText)`, 'nothing reads as missing or failed');
  await evaluate(`${row(keep)}.scrollIntoView({block:'center'})`);
  await look('works-cleared');
  await evaluate(`window.irSlow=1500;${row(keep)}.querySelector('button').click()`);
  await until(`${row(keep)}.textContent.startsWith('正在重新生成')&&!${row(keep)}.querySelector('button')`, 'making it again is shown, and cannot be started twice');
  await shot('works-making-paper-zh');
  await until(`${row(keep)}.textContent.includes('和当时刻的一样')`, 'the same image is back');
  await evaluate(`window.irSlow=0;${row(other)}.querySelector('button').click()`);
  await until(`${row(other)}.textContent.includes('和当时刻的不一样，不能刻')`, 'a different image is said as different');
  await check(`!${row(other)}.querySelector('button')`, 'and cannot be burned');
  assert.equal((await fetch(origin + '/api/iso?path=iso/other.iso')).status, 404);
  assert.equal((await fetch(origin + '/api/iso?path=iso/keepsake.iso')).status, 200);
  await look('works-remade');
  await evaluate(`${row(keep)}.querySelector('button').click()`);
  await until(`document.querySelector('.burn-page:not([hidden])')?.innerText.includes('keepsake.iso')`, 'the usual burn page opens with that image');
  await check(`document.getElementById('back').textContent.includes('返回大厅')`, 'the way back names where it goes');
  await check(`!document.querySelector('.burn-consent input').checked`, 'nothing is agreed beforehand');
  await shot('burn-again-paper-zh');

  // ---- the preview: what was cleared, the older measurement in use, and a cleared file
  async function openPreview(running) {
    await cdp('Page.navigate', {url: origin + '/home/?' + Date.now() + '#/pastworks'});
    await until(`!!document.querySelector('.pw-cell[data-id="${ready.work}"]')`, 'the library is back');
    await evaluate(`window.irRunning=${JSON.stringify(running)};document.querySelector('.pw-cell[data-id="${ready.work}"]').click()`);
    await until(`!document.querySelector('.pw-focus').hidden`, 'the work is open');
    await evaluate(`document.querySelector('.pw-open').click()`);
    await until(`document.documentElement.dataset.mode==='design'&&!document.getElementById('next').disabled`, 'the design is open');
    await delay(500); await evaluate(`document.getElementById('next').click()`);
    await until(`document.documentElement.dataset.mode==='preview'`, 'the preview is open');
  }
  await openPreview(ready.newest);
  await until(`document.querySelector('.pv-cleared')?.textContent.startsWith('删掉了 1 份旧镜像，腾出')`, 'the cleanup is said after the image is made');
  await check(`document.querySelector('.ws.pv').innerText.includes('最近一次测量（12-15 10:00）的角度修正没通过，现在用的是之前那次（12-14 09:30）')`, 'both measurements are named');
  await evaluate(`document.querySelector('.pv-cleared').scrollIntoView({block:'center'})`);
  await look('preview-cleanup');
  // the image made again above goes once more, by the core's own hand
  const again = await fetch(origin + '/api/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'random', media: 'dvd', args: {output: 'iso/last.iso', sectors: 64}})}).then(r => r.json());
  for (let i = 0; i < 400; i++) { const j = await fetch(`${origin}/api/jobs/${again.job}`).then(r => r.json()); if (j.exit !== null) { assert.ok(j.result.iso_cleanup.count >= 1, JSON.stringify(j.result)); break; } await delay(100); }
  await openPreview(null);
  await until(`!!document.querySelector('.pv [data-a="remake"]')`, 'a cleared file offers to be made again');
  await check(`document.querySelector('.ws.pv').innerText.includes('这份镜像已清理，可以重新生成。')&&!document.querySelector('.ws.pv').innerText.includes('找不到')`, 'it is not said to be missing');
  await evaluate(`document.querySelector('.pv [data-a="remake"]').scrollIntoView({block:'center'})`);
  await look('preview-cleared');
  await evaluate(`document.querySelector('.pv [data-a="remake"]').click()`);
  await until(`document.querySelector('.pv-file b')?.textContent==='keepsake.iso'&&document.getElementById('next-text').textContent.includes('刻录')`, 'the same file is ready to burn');

  // ---- the angle correction
  await cdp('Page.navigate', {url: origin + '/home/?lib#/library'});
  await until(`document.getElementById('library-resume')&&!document.getElementById('library-resume').hidden`, 'the library offers to continue');
  await until(`/12-15 10:00.*角度修正没通过.*12-14 09:30/.test(document.body.innerText)`, 'the library names both measurements');
  await check(`(()=>{const b=document.getElementById('library-resume').getBoundingClientRect();return b.height>0&&b.bottom<innerHeight&&!document.getElementById('library-more').open&&document.getElementById('library-resume').textContent==='接着测'})()`, 'continuing is in plain sight, not under Details');
  await look('library');
  await evaluate(`document.getElementById('library-resume').click()`);
  await until(`document.documentElement.dataset.mode==='cal'&&document.querySelector('.cal')?.innerText.includes('角度修正没通过')`, 'the result page says what failed');
  await check(`document.querySelector('.cal').innerText.includes('角度修正还没检查过')||document.querySelector('.cal').innerText.includes('没通过检查')`, 'with its reason');
  await check(`document.getElementById('next-text').textContent.includes('接着测')&&!document.getElementById('next').disabled`, 'and continues on the same disc');
  await check(`!document.querySelector('.cal').innerText.includes('中途停')`, 'it is not called interrupted');
  await look('calibration');
  assert.deepEqual(await evaluate('irErrors'), []);
  console.log(`PASS: cleared images and angle correction; ${checks.length} checks; ${shots}`);
} finally {
  socket?.close(); stopBrowser(browser); server?.kill(); await delay(300);
  try { removeProfile?.(dir); } catch {}
}
