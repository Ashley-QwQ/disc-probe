// A measurement disc whose check after burning failed is read again and measured, without another burn
// (incription, 2026-11-28). With --around (test_measure_around_browser.mjs) it is measured as it is, going around
// the unreadable spots; LAB_ISO names a full random-data image to follow that to its result. Real HTTP, real Disc Lab practice and shipped UI; output stays in TEMP.
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {spawn, spawnSync} from 'node:child_process';

const around=process.argv.includes('--around');
const base=process.env.REREAD_TEST_ROOT??join(tmpdir(),'discprobe-reread');mkdirSync(base,{recursive:true});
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
  // the read-back samples about every 5,500 sectors of this 524,288-sector image: two of them fall in here
  server=spawn(process.env.PYTHON??'python',['-X','utf8','-B',fixture,lab],{windowsHide:true,stdio:['ignore','pipe','pipe'],
    env:{...process.env,TEMP:base,TMP:base,READ_FAULT_LBA:process.env.READ_FAULT_LBA??'200000-210000'}});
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
  const first=await finished(started.job);
  const failed=first.events.findLast(e=>e.type==='burn_result');
  assert.equal(failed.result,'failed');assert.equal(failed.rereadable,true);assert.ok(failed.verification.unreadable>=1);
  checks.push('the burn is written, its read-back fails, and it can be read again');
  await until(`document.documentElement.dataset.mode==='cal' && document.querySelector('#next-text').textContent==='Read this disc again'`,'reading the disc again is the next step');
  await check(`document.querySelector('#cal h2').textContent==='Burn check failed'`,'titled as a failed check, not an unfinished burn');
  await check(`/could not be read, around [0-9.–]+ mm from the centre\\. Everything that was read matched/.test(document.querySelector('#cal').textContent)`,'says what happened in plain words');
  for(const theme of ['paper','dark']){await evaluate(`document.documentElement.dataset.theme=${JSON.stringify(theme)}`);await shot('reread-offer-'+theme);}

  await check(`document.querySelector('#real-measure-around')?.textContent==='Measure with this disc'`,'measuring with this disc is offered beside it');
  await check(`(()=>{const r=document.querySelector('#real-measure-around').getBoundingClientRect();return r.top>0&&r.bottom<=innerHeight})()`,'the offer is on screen without scrolling');
  if(around){
    // the same at the smallest window, in Chinese
    await cdp('Emulation.setDeviceMetricsOverride',{width:1280,height:720,deviceScaleFactor:1,mobile:false});
    await click('#lang');
    await until(`document.querySelector('#real-measure-around')?.textContent==='先用这张盘测'`,'the offer in Chinese');
    await check(`(()=>{const r=document.querySelector('#real-measure-around').getBoundingClientRect();return r.top>0&&r.bottom<=innerHeight})()`,'the offer is on screen at 1280 by 720');
    await shot('around-offer-zh-720');
    await click('#lang');
    await until(`document.querySelector('#real-measure-around')?.textContent==='Measure with this disc'`,'back to English');
    const before=(await request('/api/state')).jobs.length;
    await click('#real-measure-around');
    let measure;for(let i=0;i<600&&!measure;i++){measure=(await request('/api/state')).jobs.slice(before).find(j=>j.action==='calibrate');if(!measure)await delay(100);}
    assert.ok(measure,'measuring started: '+JSON.stringify(await evaluate('document.body.innerText.slice(-1500)')));
    assert.equal((await request('/api/state')).jobs.slice(before).some(j=>j.action==='reread'),false);
    const job=await request('/api/jobs/'+measure.id),args=job.args||{};
    assert.ok(!('iso' in args),'measuring does not burn again: '+JSON.stringify(args));
    assert.equal(args.skip_unreadable,true);assert.ok(args.avoid_mm.length>=1);
    for(const f of failed.verification.failures)assert.ok(args.avoid_mm.some(b=>{const [a,z]=b.split('-').map(Number);return a<f.radius_mm&&f.radius_mm<z;}),'goes around '+f.radius_mm+' mm: '+JSON.stringify(args.avoid_mm));
    checks.push('measuring starts without burning, going around the unreadable spots');
    if(process.env.LAB_ISO){
      const done=await finished(measure.id);
      assert.equal(done.exit,0,JSON.stringify(done.events.findLast(e=>e.type==='error')));
      await until(`document.querySelector('.cal-stamp b')?.textContent==='Usable'`,'the result is usable');
      await check(`/Skipped radii: /.test(document.querySelector('#cal').textContent)`,'the result says which radii were skipped');
      await shot('around-result');
    }else{await request('/api/jobs/'+measure.id+'/cancel',{});await finished(measure.id);}
    await check(`bcErrors.length===0`,'no browser errors');
    console.log(JSON.stringify({passed:checks.length,checks,dir,shots},null,2));
  }else{
  // the spots read now: the burn counts and measuring goes on, with no second burn
  const answers=JSON.parse(readFileSync(join(lab,'answers.json'),'utf8'));answers.faults=[];
  writeFileSync(join(lab,'answers.json'),JSON.stringify(answers));
  const before=(await request('/api/state')).jobs.length;
  await click('#next');
  let reread,measure;
  for(let i=0;i<1800&&!measure;i++){
    const jobs=(await request('/api/state')).jobs.slice(before);
    reread??=jobs.find(j=>j.action==='reread');
    measure=jobs.find(j=>j.action==='calibrate');
    if(!measure)await delay(100);
  }
  assert.ok(reread,'a reread job ran');
  const read=await request('/api/jobs/'+reread.id);
  assert.equal(read.exit,0);assert.equal(read.events.findLast(e=>e.type==='burn_result').result,'completed');
  checks.push('the second read checks out');
  assert.ok(measure,'measuring started after the second read: '+JSON.stringify(await evaluate('document.body.innerText.slice(-1500)')));
  const measuring=await request('/api/jobs/'+measure.id);
  assert.ok(!('iso' in (measuring.args||{})),'measuring does not burn again: '+JSON.stringify(measuring.args));
  checks.push('measuring goes on without burning again');
  const log=readFileSync(join(lab,'iso','stop.iso.burn.jsonl'),'utf8').trim().split(/\r?\n/).map(l=>JSON.parse(l)).filter(r=>r.type==='burn_result');
  assert.deepEqual(log.map(r=>r.result),['failed','completed']);assert.equal(log[1].reread_of,log[0].time);
  checks.push('the burn log keeps the failed check and the read that made it count');
  await shot('reread-measuring');
  await request('/api/jobs/'+measure.id+'/cancel',{});await finished(measure.id);
  await check(`bcErrors.length===0`,'no browser errors');
  writeFileSync(join(dir,'checks.json'),JSON.stringify(checks,null,2));
  console.log(JSON.stringify({passed:checks.length,dir,shots},null,2));
  }
}finally{
  writeFileSync(join(dir,'practice.log'),output);writeFileSync(join(dir,'checks.json'),JSON.stringify(checks,null,2));
  await stopBrowser(browser,socket);
  if(server?.pid && server.exitCode===null)spawnSync('taskkill',['/PID',String(server.pid),'/T','/F'],{windowsHide:true,stdio:'ignore'});
  for(const path of [join(dir,'profile'),lab])if(existsSync(path))removeProfile(path,dir);
}
