// Issue #54: after a photo calibration the page's main action goes on to the picture (from a new work and from
// the library's resumed measurement alike), the batch keeps its new preset, and a second save leaves no loose row.
// A local server replays the drive; measurements, photo records, exports and the library run the real Python
// (tests/issue54_lab_fixture.py). chrome-headless-shell only (tests/browser.mjs).
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createServer} from 'node:http';
import {readFileSync, mkdtempSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve, sep, extname} from 'node:path';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import {selectBrowser, launchBrowser, devToolsPort, stopBrowser, removeProfile} from './browser.mjs';

const base = mkdtempSync(join(process.env.ISSUE54_TEST_ROOT ?? process.env.DISCPROBE_TEST_TMP ?? tmpdir(), 'issue54-'));
const fixture = resolve('tests/issue54_lab_fixture.py');
const web = resolve('discprobe/web');
const browser = selectBrowser();
assert.ok(browser.shell, 'chrome-headless-shell is required (tests/browser.mjs)');
const profile = mkdtempSync(join(base, 'repro-profile-'));
const mid = 'RITEKF1', sectors = 2295104, drive = 'X:';
const disc = {present:true, media:'dvd', mid, kind:'DVD-R', blank:false, closed:true, sectors, capacity_sectors:sectors};
const blank = {...disc, blank:true, closed:null};
const photoRows = [1, 2].map(i => ({id:'p'+i, name:'fixture'+i+'.svg', url:'/photo-fixture.svg'}));
const capabilities = [...new Set(Object.values(JSON.parse(readFileSync(join(web, 'gui.json')))).filter(Array.isArray).flat())];
const finalOnly = process.env.ISSUE54_FINAL_ONLY === '1';
const types = {'.html':'text/html; charset=utf-8', '.js':'text/javascript', '.mjs':'text/javascript',
  '.css':'text/css', '.json':'application/json', '.webp':'image/webp', '.png':'image/png', '.svg':'image/svg+xml', '.woff2':'font/woff2'};
const requests = [];
let scenario, state, jobs = [];
let selectedDisc = disc;
let finalJob = null;
function model(op, payload) {
  const workspace = join(base, scenario === 'A' ? 'A' : 'B');
  return JSON.parse(execFileSync('python', ['-X','utf8','-B',fixture,op,workspace,JSON.stringify(payload ?? {})],
    {encoding:'utf8', env:{...process.env, PYTHONPATH:process.cwd()}}));
}
function refresh() { return state = model('state'); }
const server = createServer(async (req, res) => {
  const u = new URL(req.url, 'http://127.0.0.1');
  const route = decodeURIComponent(u.pathname);
  function json(data, status=200) { res.writeHead(status, {'Content-Type':'application/json'}); res.end(JSON.stringify(data)); }
  try {
    if (route === '/api/events') {
      if (!finalJob || u.searchParams.has('summary')) return res.writeHead(204).end();
      res.writeHead(200, {'Content-Type':'text/event-stream'});
      return res.end('event: done\ndata: '+JSON.stringify({job:finalJob,exit:0})+'\n\n');
    }
    const body = req.method === 'POST' ? JSON.parse((await Array.fromAsync(req)).join('') || '{}') : null;
    if (body && route.startsWith('/api/')) requests.push({scenario, route, body});
    if (route === '/api/version') return json({api_version:'1.3', core_version:'test',
      capabilities:finalOnly ? capabilities.filter(c=>!['works','colour-input-icc'].includes(c)) : capabilities});
    if (route === '/api/state') return json({drives:[{id:drive,name:'Issue 54 simulated drive',disc:selectedDisc}],
      jobs:[], catalogue:state.catalogue, steps:[], platform:'win32'});
    if (route === '/api/disc') return json({disc:selectedDisc});
    if (route === '/api/works') return json({works:[]});
    if (route === '/api/burn-check') return json({disc:blank, speeds_x:[4,8,16,24], gate:null});
    if (route === '/api/burn-token') return json({token:'virtual'});
    if (route === '/api/iso') return json({path:u.searchParams.get('path'), bytes:sectors*2048, sectors});
    if (route === '/api/phone-link') return json({url:null, qr_svg:null});
    if (route === '/api/phone-devices') return json({devices:[]});
    if (route === '/api/photos') return json({photos:photoRows,...(finalOnly ? {application:model('photo-status',{run:u.searchParams.get('run')})} : {})});
    if (route === '/api/compose') return json({design_npy:'designs/fixture.npy',textures:['B9','A5']});
    if (route === '/api/photo-burns') return json({burns:[{id:'fixture-burn', disc_id:'T54', burner:drive,
      path:'Disc Lab', mode:'DVD data', time:1796360000}], notes:[]});
    if (route === '/api/catalogue') {const result=model('save',body); refresh(); return json(result);}
    if (route === '/api/run') {
      let result, events = [];
      if (body.action === 'info') result = {disc:selectedDisc};
      else if (body.action === 'calibrate') {
        result = {...model('measure',body.args),disc}; refresh();
      } else if (body.action === 'checkdisc') {
        result = {path:body.args.output};
      } else if (body.action === 'burn') {
        selectedDisc = disc;
        events.push({type:'burn_result',result:'completed',burner:drive,burn_path:'Disc Lab',burn_mode:'DVD data',disc_id:'T54'});
      } else if (body.action === 'photo') result = model('photo',body.args);
      else if (body.action === 'disexport') result = model('export',body.args);
      else if (finalOnly && body.action === 'image') {
        finalJob='j-'+(jobs.length+1);
        result={path:body.args.output};
      } else throw Error('Unexpected action '+body.action);
      jobs.push({exit:0,cursor:events.length,events,result});
      return json({job:'j-'+jobs.length});
    }
    if (route.endsWith('/result-seen')) return json({});
    if (/^\/api\/jobs\/j-\d+$/.test(route)) return json(jobs[Number(route.slice(12))-1]);
    if (route.startsWith('/api/')) return json({});
    if (route === '/photo-fixture.svg') {
      res.writeHead(200, {'Content-Type':'image/svg+xml'});
      return res.end('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600"><circle cx="300" cy="300" r="270" fill="silver"/></svg>');
    }
    const file = resolve(web, '.'+(route.endsWith('/') ? route+'index.html' : route));
    if (!file.startsWith(web+sep) || /b[l]ind/i.test(file)) return res.writeHead(404).end();
    const data = readFileSync(file);
    res.writeHead(200, {'Content-Type':types[extname(file)] || 'application/octet-stream'});
    res.end(data);
  } catch (e) {
    if (route.startsWith('/api/')) console.error(route, e.message);
    json({error:e.message}, route.startsWith('/api/') ? 500 : 404);
  }
}).listen(0,'127.0.0.1');

await once(server,'listening');
const child = launchBrowser(browser,profile,['--mute-audio','--disable-component-update','--no-proxy-server',
  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1','--remote-debugging-port=0','about:blank'],
  {disableGpu:true,stdio:'ignore'});
const pending = new Map();
let socket, seq = 0;
function cdp(method, params={}) {
  const id = ++seq;
  return new Promise((done, fail) => {
    const timer = setTimeout(() => {pending.delete(id); fail(Error(method));}, 12000);
    pending.set(id, msg => {clearTimeout(timer); if (msg.error) fail(Error(msg.error.message)); else done(msg.result);});
    socket.send(JSON.stringify({id,method,params}));
  });
}
async function ev(expression) {
  const r = await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description ?? JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
const q = selector => 'document.querySelector('+JSON.stringify(selector)+')';
const shown = sel => '('+q(sel)+' && !'+q(sel)+'.hidden && '+q(sel)+'.getClientRects().length>0)';
const click = sel => ev(q(sel)+'.click()');
const mode = name => 'document.documentElement.dataset.mode==='+JSON.stringify(name);
const next = label => q('#next-text')+'?.textContent.includes('+JSON.stringify(label)+') && !'+q('#next')+'.disabled';
const library = 'document.documentElement.dataset.home==="library" && !document.documentElement.dataset.mode';
const snapshot = () => ev('({mode:document.documentElement.dataset.mode, home:document.documentElement.dataset.home,'+
  'cal:document.querySelector("#cal")?.innerText, next:document.querySelector("#next-text")?.textContent,'+
  'back:document.querySelector("#back")?.innerText, hash:location.hash,'+
  'continueWork:document.querySelector("#cal-continue-work")?.textContent,detail:[...document.querySelectorAll("#cal details")].map(d=>d.textContent),notice:document.querySelector(".pc-result")?.innerText})');
async function wait(expr, label, timeout=18000) {
  const until = Date.now()+timeout;
  while (Date.now()<until) {
    if (await ev(expr).catch(() => false)) return;
    await delay(90);
  }
  throw Error(label+' '+JSON.stringify(await snapshot()));
}
async function open(name, suffix='') {
  scenario = name; selectedDisc = name === 'A' ? blank : disc; jobs = []; refresh();
  if (name === 'A') state.catalogue.dvd = [];
  await cdp('Page.navigate',{url:'http://127.0.0.1:'+server.address().port+'/home/?fixture='+name+suffix});
  await wait('new URLSearchParams(location.search).get("fixture")==='+JSON.stringify(name)+
    ' && document.documentElement.dataset.navigation==="ready"','initial navigation');
}
async function hold() {
  await ev('document.querySelector(".kit-slide-knob").focus()');
  const end = {key:'End',code:'End',windowsVirtualKeyCode:35};
  await cdp('Input.dispatchKeyEvent',{...end,type:'keyDown'});
  await delay(1250);
  await cdp('Input.dispatchKeyEvent',{...end,type:'keyUp'});
}
async function photos() {
  await wait(next('采用结果'),'adoptable photos');
  const read = await snapshot(); delete read.detail;
  await click('#next');
  await wait(q('#cal h2')+'?.textContent==="预设已保存" && !'+q('#next')+'.disabled','photo preset saved');
  const saved=await snapshot(); delete saved.detail;
  return {read,saved,state:refresh()};
}
async function burnThenPhoto() {
  // a measured DVD goes on to the picture; the check disc is asked for on the same page
  await wait(q('#cal-want-check')+' || '+next('刻检查盘'),'saved page');
  await ev(q('#cal-want-check')+'?.click()');
  await wait(next('刻检查盘'),'offer the check disc');
  await click('#next');
  await wait(mode('burn')+' && '+q('#burn-speed')+'?.value==="8"','check burn and speed');
  const speed = await ev(q('#burn-speed')+'.value');
  await click('.burn-consent input');
  await wait('!'+q('#next')+'.disabled','mock check burn enabled');
  await hold();
  await wait(next('拍照'),'completed mocked check burn');
  await click('#next');
  return {speed,...await photos()};
}

const evidence = {};
try {
  const port = await devToolsPort(child);
  const targets = await fetch('http://127.0.0.1:'+port+'/json/list').then(r=>r.json());
  socket = new WebSocket(targets.find(x=>x.type==='page').webSocketDebuggerUrl);
  await once(socket,'open');
  socket.onmessage = ({data})=>{const m=JSON.parse(data); const f=pending.get(m.id); if(pending.delete(m.id)) f(m);};
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:960,deviceScaleFactor:1,mobile:false});
  await cdp('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:"localStorage.setItem('dp-lang','zh');localStorage.setItem('dp-disc-kind','[\"dvd\",\"-R\"]');"});
  if (finalOnly) {
    await open('B','#/library');
    await wait(library+' && !'+q('#next')+'.disabled','resumed batch in library');
    await click('#next');
    await wait(mode('design'),'design from resumed DVD');
    await ev("(async()=>{const design=await import('./design.js'), a=design.editorActions();"+
      "const c=document.createElement('canvas'); c.width=c.height=128; c.getContext('2d').fillRect(20,20,88,88);"+
      "await a.importFiles([new File([await new Promise(r=>c.toBlob(r))],'fixture.png',{type:'image/png'})]);"+
      "a.state().layers.forEach(l=>Object.assign(l,{x:39,y:0,width:24}));a.editor.invalidate();})()");
    await click('#next');
    await wait(mode('preview')+' && '+next('生成并去刻录'),'preview permits final image');
    await wait(q('.pv-checkdisc h3')+'?.textContent.includes("检查完成")','preview gets real photo eligibility');
    evidence.previewCorrection=await ev(q('.pv-checkdisc')+'.innerText');
    await click('#next');
    await wait(mode('burn'),'burn confirmation page for final ISO');
    evidence.final=await snapshot();
    assert.equal(requests.find(x=>x.body.action==='image').body.args.geo,state.catalogue.dvd[0].geo);
    assert.ok(!requests.some(x=>x.route==='/api/run' && x.body.action==='burn'));
    console.log('Final',JSON.stringify(evidence));
  } else {
  scenario='A'; model('empty');
  scenario='B'; model('seed');
  // A: a new work calibrates a new batch, then the saved page goes back to that work with the batch
  await open('A');
  await click('#next');
  await wait(shown('.np-cal-go')+' && '+q('#np-batch')+'?.placeholder.includes("RITEKF1")','new work calibration');
  await ev(q('.np-name')+'.value="我的作品"; '+q('.np-name')+'.dispatchEvent(new Event("input",{bubbles:true}))');
  await click('.np-cal-go');
  await wait(mode('cal'),'new calibration');
  selectedDisc = disc;
  await click('#next');
  await wait(shown('#measurement-confirm'),'confirm simulated measurement disc');
  await click('#measurement-confirm');
  await click('#next');
  await wait(next('保存测量'),'new measurement finished');
  await click('#next');
  evidence.A = await burnThenPhoto();
  assert.equal(evidence.A.speed, '8');
  assert.equal(evidence.A.saved.next, '继续做图，刻成品');
  assert.doesNotMatch(evidence.A.saved.cal, /点“继续做图，刻成品”|回到上一步/);
  const savedA = requests.filter(x => x.scenario === 'A' && x.route === '/api/catalogue').at(-1).body;
  assert.equal(savedA.geo, 'results/geo-X-20261204-131245');
  const rowA = refresh().catalogue.dvd.find(x => x.id === savedA.id);
  assert.equal(rowA.preset, savedA.preset);
  await click('#next');
  await wait(mode('newplan')+' && '+q('#np-batch')+'?.value==="RITEKF1"','A goes on to its work with the batch');
  assert.equal(await ev(q('.np-name')+'.value'), '我的作品');

  // B: the library resumes an interrupted measurement of a batch that already had a usable one
  await open('B','#/library');
  await wait(library+' && '+shown('#library-resume'),'library resume button');
  await click('#library-resume');
  await wait(next('续测')+' || '+next('补测'),'resume review');
  await click('#next');
  await wait(next('保存测量'),'resumed measurement finished');
  await click('#next');
  evidence.B = await burnThenPhoto();
  assert.equal(evidence.B.speed, '8');
  assert.equal(evidence.B.saved.next, '继续做图，刻成品');
  assert.equal(await ev(q('#cal-saved-back')+'.textContent'), '回到大厅');
  const savedB = requests.filter(x => x.scenario === 'B' && x.route === '/api/catalogue').at(-1).body;
  assert.equal(savedB.geo, 'results/geo-X-20261204-151245', 'the resumed measurement is the one linked');
  const rowB = refresh().catalogue.dvd.find(x => x.id === savedB.id);
  assert.equal(rowB.preset, savedB.preset, 'the library shows the new preset');
  assert.ok(!state.catalogue.dvd.some(x => x.id.startsWith('preset:')), 'no earlier preset left as a loose row');
  await click('#next');
  await wait(mode('newplan')+' && '+q('#np-batch')+'?.value==="RITEKF1"','B opens a new work with the batch');

  // B again, through the library's check-disc photo entry: a second save keeps the first preset with the batch
  await open('C','#/library');
  await wait(library+' && '+shown('#library-check-photo'),'saved-burn photo entry');
  await click('#library-check-photo');
  await wait(next('确认这次刻录'),'select recorded check disc');
  await click('#next');
  evidence.C = await photos();
  assert.equal(evidence.C.saved.next, '继续做图，刻成品');
  const after = refresh();
  const rowC = after.catalogue.dvd.find(x => x.id === savedB.id);
  assert.notEqual(rowC.preset, savedB.preset);
  assert.ok(after.metadata[savedB.id].earlier_presets.includes(savedB.preset));
  assert.ok(!after.catalogue.dvd.some(x => x.id.startsWith('preset:')), 'the earlier preset is not a loose row');
  await click('#next');
  await wait(mode('newplan')+' && '+q('#np-batch')+'?.value==="RITEKF1"','C opens a new work with the batch');
  console.log('PASS: issue #54 flows (new work, library resume, library check-disc photos)');
  }
} finally {
  await stopBrowser(child,socket);
  removeProfile(profile,base);
  if (!process.env.ISSUE54_KEEP) rmSync(base, {recursive:true, force:true});
  server.closeAllConnections();
  await new Promise(done=>server.close(done));
}
