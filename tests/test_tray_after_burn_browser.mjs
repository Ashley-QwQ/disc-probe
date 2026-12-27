// A laptop drive ends a burn with its tray out: the page asks for it and goes on, instead of failing the check
// (Mistyk, 2026-12-26). Real HTTP, real Disc Lab practice and shipped UI; output stays in TEMP.
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {spawn, spawnSync} from 'node:child_process';

const base=process.env.TRAY_TEST_ROOT??join(tmpdir(),'discprobe-tray');mkdirSync(base,{recursive:true});
const dir=mkdtempSync(join(base,'browser-')),lab=join(dir,'lab'),shots=join(base,'shots');mkdirSync(shots,{recursive:true});
const edge=selectBrowser({legacy: ['PASTWORKS_TEST_BROWSER']});
const delay=ms=>new Promise(r=>setTimeout(r,ms));
let server,browser,socket,seq=0,origin,output='';const pending=new Map(),checks=[];
const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}));});
async function evaluate(expression){const r=await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});assert.ok(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value;}
async function until(expression,message){const deadline=Date.now()+Number(process.env.BROWSER_WAIT_MS||90000);while(Date.now()<deadline){let ok=false;try{ok=await evaluate(expression);}catch{}if(ok)return;await delay(100);}throw Error(message+': '+JSON.stringify(await evaluate('({errors:window.bcErrors,text:document.body.innerText.slice(-3000)})')));}
async function check(expression,message){assert.ok(await evaluate(expression),message);checks.push(message);}
async function shot(name){await evaluate('document.fonts.ready');await delay(120);const r=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});writeFileSync(join(shots,name+'.png'),Buffer.from(r.data,'base64'));}
async function request(path,body){const r=await fetch(origin+path,{method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});const data=await r.json();assert.ok(r.ok,JSON.stringify(data));return data;}
async function finished(id){let job;for(let i=0;i<1800;i++){job=await request('/api/jobs/'+id);if(job.exit!==null)return job;await delay(100);}throw Error('job did not finish: '+id);}
const click=selector=>evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
try{
  const fixture=resolve('tests/burn_cancel_lab_fixture.py');
  server=spawn(process.env.PYTHON??'python',['-X','utf8','-B',fixture,lab],{windowsHide:true,stdio:['ignore','pipe','pipe'],
    env:{...process.env,TEMP:base,TMP:base,LAB_OPENS_AFTER_BURN:'1'}});
  server.stdout.on('data',b=>output+=b);server.stderr.on('data',b=>output+=b);
  let ready;for(let i=0;i<300&&!ready;i++){try{ready=JSON.parse(readFileSync(join(lab,'ready.json'),'utf8'));}catch{}if(!ready)await delay(100);}assert.ok(ready,output);
  origin=`http://127.0.0.1:${ready.port}`;
  let live=false;for(let i=0;i<300&&!live;i++){try{live=(await fetch(origin+'/api/state')).ok;}catch{}if(!live)await delay(100);}assert.ok(live,output);
  await request('/api/burn-speeds?drive=X%3A&media=dvd');
  const payload={action:'calibrate',media:'dvd',drive:'X:',args:{iso:'iso/stop.iso',speed:'4x',burn_speed:4,sectors:2298496}};

  // start the calibration first: the page, opened while it runs, follows it
  const token=await request('/api/burn-token',payload);
  const started=await request('/api/run',{...payload,burn_token:token.token});
  browser=launchBrowser(edge, join(dir,'profile'), ['--mute-audio','--disable-component-update','--remote-debugging-port=0','about:blank'],{disableGpu: true, windowsHide:true,stdio:'ignore'});
  let port;for(let i=0;i<100&&!port;i++){try{port=readFileSync(devToolsPortFile(browser),'utf8').split(/\r?\n/)[0];}catch{}if(!port)await delay(100);}assert.ok(port);
  const targets=await fetch(`http://127.0.0.1:${port}/json/list`).then(r=>r.json());
  socket=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  socket.onmessage=({data})=>{const m=JSON.parse(data),p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result);}};
  await cdp('Page.enable');await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`localStorage.setItem('dp-lang','en');window.bcErrors=[];addEventListener('error',e=>bcErrors.push(e.message));addEventListener('unhandledrejection',e=>bcErrors.push(String(e.reason)));`});
  await cdp('Page.navigate',{url:origin+'/home/'});
  await until(`document.documentElement.dataset.mode==='cal'`,'the page follows the running calibration');
  const h2=text=>`document.querySelector('#cal h2')?.textContent===${JSON.stringify(text)}`;
  await until(h2('Push the tray back in'),'the page asks for the tray instead of failing the check');
  await check(`/The write is done\. Leave the disc on the tray/.test(document.querySelector('#cal').textContent)`,'says the write is done and what to do');
  await check(`document.querySelector('#job-name').textContent==='Push the tray back in'`,'the task bar says it too');
  for(const theme of ['paper','dark']){await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(theme)}`);await shot('tray-'+theme);}
  await cdp('Emulation.setDeviceMetricsOverride',{width:1280,height:720,deviceScaleFactor:1,mobile:false});
  await click('#lang');await until(h2('把托盘推回去'),'in Chinese');await shot('tray-zh-720');
  await click('#lang');await until(h2('Push the tray back in'),'back to English');

  // stopping here loses nothing: the disc is written and can be read again
  await click('#job-cancel');
  await check(`!document.querySelector('.burn-stop')`,'stopping the wait needs no slider: nothing is being written');
  const first=await finished(started.job),failed=first.events.findLast(e=>e.type==='burn_result');
  assert.equal(failed.rereadable,true);assert.equal(failed.verification.unreadable,0);assert.equal(failed.verification.not_ready,'open');
  assert.equal(first.events.findLast(e=>e.type==='cancelled').phase,'read-back');
  checks.push('nothing is called unreadable, and the burn can be read again');
  await until(`document.querySelector('#next-text').textContent==='Read this disc again'`,'reading again is the next step');
  await check(`/not in the drive for the check\. Push the tray all the way in/.test(document.querySelector('#cal').textContent)`,'says why and what to do');
  await check(h2('Check not finished'),'the unfinished check is not called a failed one');
  await shot('tray-stopped');

  // reading again with the tray still out waits too; closing it is all that is needed
  const before=(await request('/api/state')).jobs.length;
  await click('#next');
  await until(h2('Push the tray back in'),'reading again waits for the tray');
  await shot('tray-reread');
  const box=JSON.parse(readFileSync(join(lab,'box.json'),'utf8'));
  const closed=spawnSync(process.env.PYTHON??'python',['-X','utf8','-B','-m','disclab','tray','--lab',lab,'--drive','X:','--disc',box.discs[0]],{windowsHide:true,encoding:'utf8'});
  assert.equal(closed.status,0,closed.stderr);
  let reread,measure;
  for(let i=0;i<900&&!measure;i++){const jobs=(await request('/api/state')).jobs.slice(before);reread??=jobs.find(j=>j.action==='reread');measure=jobs.find(j=>j.action==='calibrate');if(!measure)await delay(100);}
  assert.ok(reread&&measure,'measuring follows by itself: '+JSON.stringify(await evaluate('document.body.innerText.slice(-1500)')));
  const read=await request('/api/jobs/'+reread.id);
  assert.equal(read.exit,0);assert.equal(read.events.findLast(e=>e.type==='burn_result').verification.ok,96);
  checks.push('with the tray closed all 96 spots read, and measuring starts without another burn');
  await request('/api/jobs/'+measure.id+'/cancel',{});await finished(measure.id);

  // the picture's burn page: the same words, and the same way back after stopping
  await evaluate(`(async()=>{
    const burn=await import('./burn.js'),backend=await import('./api.js');window.bcBurnProgress=null;window.bcBurnStops=0;
    const api={backend,lang:()=>'en',reduce:true,$:id=>document.getElementById(id),meta:await fetch('rows.json').then(r=>r.json()),cam:document.querySelector('.cam'),burnerLayer:document.querySelector('.layer.burner'),
      focusDrive(){},placeDisc(){},setTray(){},nextWhy(){}};
    burn.start(api,{media:'dvd',item:{name:'tray test'},iso:{path:'iso/stop.iso',sectors:262144,bytes:536870912},drive:{id:'X:',name:'Disc Lab',speeds:[4]},discIn:true,back(){},
      burn(onProgress){window.bcBurnProgress=onProgress;return {cancel(){bcBurnStops++;onProgress({burnResult:${JSON.stringify(failed)}});onProgress({status:'cancelled'})}}}});
  })()`);
  await click('.burn-consent input');
  await evaluate(`document.querySelector('.next-confirm .kit-slide-knob').focus()`);
  const space=type=>cdp('Input.dispatchKeyEvent',{type,key:' ',code:'Space',windowsVirtualKeyCode:32,text:type==='keyDown'?' ':undefined});
  await space('keyDown');await delay(1150);await space('keyUp');
  await until(`!!window.bcBurnProgress`,'the burn starts');
  await evaluate(`bcBurnProgress({progress:1});bcBurnProgress({tray:'open'})`);
  const result=`document.querySelector('.burn-result')`;
  await check(`${result}.querySelector('h2').textContent==='Push the tray back in'`,'the burn page asks for the tray');
  await shot('tray-burn-page');
  await click('.burn-actions [data-a="cancel"]');
  await check(`bcBurnStops===1&&!document.querySelector('.burn-stop')`,'stopping the wait there is immediate');
  await until(`${result}.querySelector('h2').textContent==='Check stopped'`,'a stopped check is not called a lost disc');
  await check(`/The disc is written/.test(${result}.textContent)&&!document.querySelector('[data-a="reread"]').hidden`,'and the disc can be read again');
  await shot('tray-burn-page-stopped');
  await check(`bcErrors.length===0`,'no browser errors');
  console.log(JSON.stringify({passed:checks.length,checks,dir,shots},null,2));
}finally{
  writeFileSync(join(dir,'practice.log'),output);writeFileSync(join(dir,'checks.json'),JSON.stringify(checks,null,2));
  await stopBrowser(browser,socket);
  if(server?.pid && server.exitCode===null)spawnSync('taskkill',['/PID',String(server.pid),'/T','/F'],{windowsHide:true,stdio:'ignore'});
  for(const path of [join(dir,'profile'),lab])if(existsSync(path))removeProfile(path,dir);
}
