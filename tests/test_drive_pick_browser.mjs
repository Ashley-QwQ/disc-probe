// Two drives connected: every page that burns or measures says which one it uses and lets it be changed.
// The page is the real one, the server is a fixture: no drive, no burn. Screenshots go to DRIVE_PICK_SHOTS.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {mkdirSync, readFileSync, mkdtempSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve, sep, extname} from 'node:path';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import {selectBrowser, launchBrowser, devToolsPort, stopBrowser, removeProfile} from './browser.mjs';
import {burnDrive, drivePickHTML} from '../discprobe/web/home/drive-pick.mjs';

const two = [{id:'G:', summary:'G: · "slim" · 没有盘'}, {id:'H:', summary:'H: · GH70N'}];
assert.equal(burnDrive(two, {}).id, 'G:');
assert.equal(burnDrive(two, {selected:'H:'}).id, 'H:');
assert.equal(burnDrive(two, {selected:'G:', measuredOn:'h:'}).id, 'H:');
assert.equal(burnDrive(two, {picked:true, selected:'G:', measuredOn:'H:'}).id, 'G:');
assert.equal(burnDrive(two, {selected:'X:', measuredOn:'Y:'}).id, 'G:');
assert.equal(burnDrive([], {selected:'H:'}), null);
assert.equal(drivePickHTML(two.slice(1), 'H:', {label:'x'}), '');
assert.match(drivePickHTML(two, 'H:', {label:'x'}), /value="H:" selected/);
assert.doesNotMatch(drivePickHTML(two, 'H:', {label:'x'}), /"slim"/);

const web = resolve('discprobe/web'), shots = process.env.DRIVE_PICK_SHOTS;
if (shots) mkdirSync(shots, {recursive:true});
const manifest = JSON.parse(readFileSync(join(web, 'gui.json')));
const types = {'.html':'text/html; charset=utf-8', '.js':'text/javascript', '.mjs':'text/javascript',
  '.css':'text/css', '.json':'application/json', '.webp':'image/webp', '.png':'image/png', '.svg':'image/svg+xml', '.woff2':'font/woff2'};
const blank = {present:true, media:'dvd', mid:'RITEKF1', kind:'DVD-R', blank:true, sectors:2295104, tray:'ready'};
const empty = {present:false, tray:'empty'};
const written = {...blank, blank:false, closed:true};
let discs, calls = [];
const names = {'G:':'SLIM DVDRW GUD1N', 'H:':'HL-DT-ST DVDRAM GH70N'};
const batch = (id, geo) => ({id, row:'dvd', name:id, mid:'RITEKF1', s:'good', kind:'DVD-R', last:'2026-12-20', drive:'GH70N',
  geo, preset:'p.json', sectors:2295104, capacity_sectors:2295104, history:[]});
const catalogue = {dvd:[batch('elsewhere', 'results/imported-1'), batch('on-H', 'results/geo-H-20261220-120000')], cd:[], bd:[]};
const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost'), route = decodeURIComponent(url.pathname);
  const json = (data, status = 200) => { res.writeHead(status, {'Content-Type':'application/json'}); res.end(JSON.stringify(data)); };
  const body = req.method === 'POST' ? JSON.parse((await Array.fromAsync(req)).join('') || '{}') : null;
  if (body) calls.push({route, body});
  if (route === '/api/version') return json({api_version:'1.5', capabilities:[...manifest.required_capabilities, ...manifest.optional_capabilities]});
  if (route === '/api/state') return json({platform:'win32', catalogue, jobs:[], steps:[],
    drives:Object.keys(names).map(id => ({id, name:names[id], disc:null}))});
  if (route === '/api/disc') return json({disc:discs[body.drive]});
  if (route === '/api/burn-check') {
    const disc = discs[body.drive];
    return json({disc, speeds_x:disc.blank ? [4, 8, 16] : [], gate:disc.blank ? null : {code:disc.present ? 'finalized' : 'no_disc'}});
  }
  if (route === '/api/events') { res.writeHead(200, {'Content-Type':'text/event-stream'});
    return res.end('retry: 30000\nevent: done\ndata: {"type":"done","job":"made","exit":0}\n\n'); }
  if (route === '/api/run') return ['checkdisc', 'info', 'swap'].includes(body.action) ? json({job:body.action === 'checkdisc' ? 'made' : body.action}) : json({error:'no jobs here'}, 400);
  if (route === '/api/iso') return json({path:url.searchParams.get('path'), bytes:2048, sectors:1});
  if (route === '/api/works') return json([]);
  if (route.startsWith('/api/')) return json({});
  const file = resolve(web, '.' + (route.endsWith('/') ? route + 'index.html' : route));
  if (!file.startsWith(web + sep) || /b[l]ind/i.test(file)) return res.writeHead(404).end();
  try { const data = readFileSync(file); res.writeHead(200, {'Content-Type':types[extname(file)] || 'application/octet-stream'}); res.end(data); }
  catch { res.writeHead(404).end(); }
}).listen(0, '127.0.0.1');
await once(server, 'listening');

const base = mkdtempSync(join(tmpdir(), 'drive-pick-')), profile = join(base, 'profile');
const child = launchBrowser(selectBrowser(), profile, ['--mute-audio', '--remote-debugging-port=0', 'about:blank'], {disableGpu:true, stdio:'ignore'});
const pending = new Map();
let socket, seq = 0;
const cdp = (method, params = {}) => new Promise((done, fail) => {
  const id = ++seq, timer = setTimeout(() => fail(Error(`${method} did not answer: ${params.expression ?? params.url ?? ''}`)), 12000);
  pending.set(id, m => { clearTimeout(timer); if (m.error) fail(Error(m.error.message)); else done(m.result); });
  socket.send(JSON.stringify({id, method, params}));
});
async function ev(expression) {
  const r = await cdp('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
  assert.ok(!r.exceptionDetails, r.exceptionDetails?.exception?.description);
  return r.result.value;
}
async function until(expression, name) {
  for (const end = Date.now() + 12000; Date.now() < end; await delay(50)) if (await ev(expression).catch(() => false)) return;
  throw Error(name + ' ' + await ev('JSON.stringify({mode:document.documentElement.dataset.mode, errors:window.dpErrors, text:document.body.innerText.slice(-900)})'));
}
const shot = async (name) => shots && writeFileSync(join(shots, name + '.png'), Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64'));
const choose = (selector, id) => ev(`(() => { const s = document.querySelector('${selector}'); s.value = '${id}'; s.dispatchEvent(new Event('change', {bubbles:true})); })()`);
const checked = () => calls.filter(c => c.route === '/api/burn-check').at(-1)?.body.drive;
let visits = 0;
async function home({fresh = true} = {}) {
  calls = [];
  const query = `?case=${++visits}`;
  await cdp('Page.navigate', {url:`http://127.0.0.1:${server.address().port}/home/${query}#/lobby`});
  await until(`location.search === '${query}'` + ' && document.documentElement.dataset.navigation === "ready" && !document.getElementById("next").disabled', 'lobby');
  if (fresh) { await ev('sessionStorage.clear(), 0'); return home({fresh:false}); }
}
const picker = `document.querySelector('.burn-facts .drive-pick')`;
async function burnCheckDisc(index) {
  await ev('document.getElementById("library")?.click(), 0');
  await until('document.documentElement.dataset.home === "library"', 'library');
  await ev(`document.querySelector('.kind[data-col="dvd"]').click(), 0`);
  await ev(`document.querySelector('.shelf-batch[data-index="${index}"]').click(), 0`);
  await ev(`document.getElementById('library-check').click(), 0`);
  await until(`document.documentElement.dataset.mode === 'burn' && ${picker} && !${picker}.disabled`, 'burn page with its drives');
}
try {
  const port = await devToolsPort(child);
  const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page');
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => { const m = JSON.parse(data);
    if (m.method === 'Page.javascriptDialogOpening') cdp('Page.handleJavaScriptDialog', {accept:true});   // leaving an open page
    pending.get(m.id)?.(m); pending.delete(m.id); };
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', {width:1280, height:720, deviceScaleFactor:1, mobile:false});
  await cdp('Emulation.setEmulatedMedia', {features:[{name:'prefers-reduced-motion', value:'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`window.dpErrors=[];addEventListener('error',e=>dpErrors.push(e.message));
    addEventListener('unhandledrejection',e=>dpErrors.push(String(e.reason)));try{localStorage.setItem('dp-lang','zh');localStorage.setItem('dp-sound','off');}catch{}`});

  // The first letter is empty and the measurement names no drive: the burn page opens on the drive with the blank.
  discs = {'G:':empty, 'H:':blank};
  await home();
  await burnCheckDisc(0);
  assert.equal(await ev(`${picker}.value`), 'H:');
  assert.equal(checked(), 'H:');
  assert.match(await ev(`${picker}.selectedOptions[0].textContent`), /^H: · HL-DT-ST DVDRAM GH70N/);
  await shot('burn');
  // A fast speed says what can happen, next to the list; 8× says nothing.
  const pickSpeed = v => ev(`(()=>{const s=document.querySelector('#burn-speed');s.value='${v}';s.onchange();const p=document.querySelector('.burn-speed p');return p.hidden?'':p.textContent;})()`);
  assert.match(await pickSpeed(16), /中途停下.*8×/);
  assert.equal(await ev('document.scrollingElement.scrollHeight<=innerHeight && document.scrollingElement.scrollWidth<=innerWidth'), true);
  await shot('burn-fast');
  assert.equal(await pickSpeed(8), '');
  // the list keeps inside its column: nothing on the page scrolls sideways
  assert.equal(await ev(`(() => { const p = document.querySelector('.burn-page'), f = document.querySelector('.burn-facts');
    return p.scrollWidth <= p.clientWidth && f.scrollWidth <= f.clientWidth && ${picker}.getBoundingClientRect().height >= 36; })()`), true);

  // Changed by hand: the other drive is checked, its speeds are read again, nothing is confirmed on its behalf.
  discs['G:'] = {...blank, mid:'OTHER'};
  await ev(`document.querySelector('.burn-panel > .burn-consent input').checked = true, 0`);
  await choose('.burn-facts .drive-pick', 'G:');
  await until(`${picker}.value === 'G:' && !${picker}.disabled && document.querySelector('.burn-speed select').options.length === 3`, 'G: checked');
  assert.equal(checked(), 'G:');
  assert.equal(await ev(`document.querySelector('.burn-panel > .burn-consent input').checked`), false);

  // The pick outlasts a reload and wins over the drive the measurement came from.
  await home({fresh:false});
  assert.match(await ev('document.getElementById("drivebar-disc").textContent'), /^G:/);
  await burnCheckDisc(1);
  assert.equal(await ev(`${picker}.value`), 'G:');
  // Without a pick the measured drive comes first, as before, even with a blank in the other one.
  discs = {'G:':blank, 'H:':blank};
  await home();
  await burnCheckDisc(1);
  assert.equal(checked(), 'H:');
  // ... and a drive holding only a written disc is not worth leaving it for.
  discs = {'G:':written, 'H:':empty};
  await home();
  await burnCheckDisc(1);
  assert.equal(checked(), 'H:');

  // The lobby's drive line opens the same list.
  discs = {'G:':empty, 'H:':blank};
  await home();
  await until(`document.getElementById('drivebar-disc').textContent.startsWith('H:')`, 'the lobby finds the disc');
  assert.equal(await ev(`document.getElementById('drivebar-pick').getClientRects().length`), 1);
  await shot('lobby');
  await choose('#drivebar-pick', 'G:');
  await until(`document.getElementById('drivebar-disc').textContent.startsWith('G:')`, 'the lobby follows the pick');
  await delay(300);
  assert.match(await ev(`document.getElementById('drivebar-disc').textContent`), /^G:/);

  // The calibration page turns to the drive by itself; that is not a pick, so it still finds the disc.
  discs = {'G:':empty, 'H:':empty};
  await home();
  await ev('document.getElementById("library")?.click(), 0');
  await until('document.documentElement.dataset.home === "library"', 'library');
  await ev(`document.querySelector('.kind[data-col="dvd"]').click(), 0`);
  await ev(`document.querySelector('.shelf-batch[data-index="0"]').click(), 0`);
  await ev(`document.getElementById('library-calibrate').click(), 0`);
  await until(`document.documentElement.dataset.mode === 'cal' && document.getElementById('cal-drive') && !document.getElementById('next').disabled`, 'calibration page');
  assert.equal(await ev(`document.getElementById('cal-drive').value`), 'G:');
  assert.equal(await ev(`document.getElementById('drivebar-pick').getClientRects().length`), 0);
  await shot('calibrate');
  discs['H:'] = blank;
  await ev(`document.getElementById('next').click(), 0`);
  for (const end = Date.now() + 15000; Date.now() < end && !calls.some(c => c.body.action === 'info'); await delay(50));
  assert.equal(calls.find(c => c.body.action === 'info')?.body.drive, 'H:');
  assert.deepEqual(await ev('dpErrors'), []);
  console.log('drive pick: ok');
} catch (error) { console.error(error); process.exitCode = 1;
} finally {
  socket?.close(); server.close(); server.closeAllConnections?.();
  await stopBrowser(child); await removeProfile(profile, base);
}
