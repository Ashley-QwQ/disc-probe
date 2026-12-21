import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {spawn, spawnSync} from 'node:child_process';

const base=process.env.BACKGROUND_TEST_ROOT??join(tmpdir(),'discprobe-background');mkdirSync(base,{recursive:true});
const dir=mkdtempSync(join(base,'browser-')),lab=join(dir,'lab'),shots=join(base,'shots');mkdirSync(shots,{recursive:true});
const edge=selectBrowser({legacy: ['PASTWORKS_TEST_BROWSER']});
const delay=ms=>new Promise(r=>setTimeout(r,ms));
let server,browser,socket,seq=0,origin,output='';const pending=new Map(),checks=[];
const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}));});
async function evaluate(expression){const r=await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});assert.ok(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value;}
async function until(expression,message){const deadline=Date.now()+Number(process.env.BROWSER_WAIT_MS||60000);while(Date.now()<deadline){let ok=false;try{ok=await evaluate(expression);}catch{}if(ok)return;await delay(50);}throw Error(message+': '+JSON.stringify(await evaluate('({errors:window.bcErrors,text:document.body.innerText.slice(-3000)})')));}
async function check(expression,message){assert.ok(await evaluate(expression),message);checks.push(message);}
async function shot(name){await evaluate('document.fonts.ready');await delay(120);const r=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});writeFileSync(join(shots,name+'.png'),Buffer.from(r.data,'base64'));}
async function request(path,body){const r=await fetch(origin+path,{method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});const data=await r.json();assert.ok(r.ok,JSON.stringify(data));return data;}
const click=selector=>evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
async function pointerClick(selector){
  const point=await evaluate(`(()=>{const el=document.querySelector(${JSON.stringify(selector)}),r=el.getBoundingClientRect();
    const x=r.x+r.width/2,y=r.y+r.height/2;return el.contains(document.elementFromPoint(x,y))?{x,y}:null;})()`);
  assert.ok(point,selector+' must receive clicks at its center');
  await cdp('Input.dispatchMouseEvent',{...point,type:'mousePressed',button:'left',clickCount:1});
  await cdp('Input.dispatchMouseEvent',{...point,type:'mouseReleased',button:'left',clickCount:1});
}
const key=async(type,value)=>cdp('Input.dispatchKeyEvent',{type,key:value,code:value===' '?'Space':value,windowsVirtualKeyCode:value==='Enter'?13:value==='Escape'?27:value===' '?32:35});
async function drag(complete=true){
  const r=await evaluate(`(()=>{const k=document.querySelector('.burn-stop .kit-slide-knob').getBoundingClientRect(),t=document.querySelector('.burn-stop .kit-slide-track').getBoundingClientRect();return {x:k.x+k.width/2,y:k.y+k.height/2,end:t.right-k.width/2-4};})()`);
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',x:r.x,y:r.y,button:'left',clickCount:1});
  await cdp('Input.dispatchMouseEvent',{type:'mouseMoved',x:complete?r.end:r.x+20,y:r.y,button:'left',buttons:1});
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',x:complete?r.end:r.x+20,y:r.y,button:'left',clickCount:1});
}
try{
  const fixture=resolve('tests/burn_cancel_lab_fixture.py');
  server=spawn(process.env.PYTHON??'python',['-X','utf8','-B',fixture,lab],{windowsHide:true,stdio:['ignore','pipe','pipe'],env:{...process.env,TEMP:base,TMP:base}});
  server.stdout.on('data',b=>output+=b);server.stderr.on('data',b=>output+=b);
  let ready;for(let i=0;i<300&&!ready;i++){try{ready=JSON.parse(readFileSync(join(lab,'ready.json'),'utf8'));}catch{}if(!ready)await delay(100);}assert.ok(ready,output);
  origin=`http://127.0.0.1:${ready.port}`;
  let live=false;for(let i=0;i<300&&!live;i++){try{live=(await fetch(origin+'/api/state')).ok;}catch{}if(!live)await delay(100);}assert.ok(live,output);
  await request('/api/burn-speeds?drive=X%3A&media=dvd');
  const payload={action:'calibrate',media:'dvd',drive:'X:',args:{iso:'iso/stop.iso',speed:'4x',burn_speed:4}};
  const token=await request('/api/burn-token',payload);
  const job=await request('/api/run',{...payload,burn_token:token.token});
  browser=launchBrowser(edge, join(dir,'profile'), ['--mute-audio','--remote-debugging-port=0','about:blank'],{disableGpu: true, windowsHide:true,stdio:'ignore'});
  let port;for(let i=0;i<100&&!port;i++){try{port=readFileSync(devToolsPortFile(browser),'utf8').split(/\r?\n/)[0];}catch{}if(!port)await delay(100);}assert.ok(port);
  const targets=await fetch(`http://127.0.0.1:${port}/json/list`).then(r=>r.json());
  socket=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  socket.onmessage=({data})=>{const m=JSON.parse(data),p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result);}};
  await cdp('Page.enable');await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  // Windows Server turns animation effects off, which a headless browser can report as reduced motion; start from no preference.
  await cdp('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'no-preference'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`localStorage.setItem('dp-lang','zh');window.bcErrors=[];addEventListener('error',e=>bcErrors.push(e.message));addEventListener('unhandledrejection',e=>bcErrors.push(String(e.reason)));`});
  await cdp('Page.navigate',{url:origin+'/home/'});
  await until(`document.documentElement.dataset.mode==='cal' && document.querySelector('#job-cancel').textContent==='停止刻录'`,'live calibration attached in burn phase');
  // The tab goes to the background while the burn goes on, then comes back: every number on the page is the current
  // one from the first frame, the same as the tab's title (the title is updated by the browser even when hidden).
  const {windowId}=await cdp('Browser.getWindowForTarget');
  const windowState=state=>cdp('Browser.setWindowBounds',{windowId,bounds:{windowState:state}});
  await until(`/\\d/.test(document.querySelector('.cs-big b')?.textContent||'') && /^\\d+%/.test(document.title)`,'the burn shows its percent');
  await evaluate(`(()=>{
    const root=document.documentElement,bar=document.querySelector('.job-bar');
    const shown=el=>el?.querySelector('.kit-sr')?.textContent??el?.textContent;
    window.bgRead=at=>({at,title:parseInt(document.title),big:parseInt(shown(document.querySelector('.cs-big b'))),
      rolling:[...document.querySelectorAll('.cs-big *')].some(e=>e.getAnimations().some(a=>a.playState==='running')),
      value:Math.round(Number(bar.style.getPropertyValue('--p'))*1000)/10,drawn:Math.round(Number(getComputedStyle(bar).getPropertyValue('--p'))*1000)/10});
    window.bgFrames=[];window.bgHidden=null;
    document.addEventListener('visibilitychange',()=>{
      if(document.hidden){window.bgHidden=window.bgRead('hidden');return;}
      let n=0;const frame=()=>{window.bgFrames.push(window.bgRead(n));if(++n<12)requestAnimationFrame(frame);};requestAnimationFrame(frame);
    });
  })()`);
  await windowState('minimized');
  await until(`document.hidden && !!window.bgHidden`,'the page is in the background');
  const away=await evaluate('window.bgHidden');
  await until(`parseInt(document.title)>=${away.title}+12`,'the burn goes on behind');
  await windowState('normal');
  await until(`window.bgFrames.length===12`,'the page is drawn again');
  const frames=await evaluate('window.bgFrames');
  console.log(JSON.stringify({away,frames}));
  for(const f of frames){
    assert.ok(Math.abs(f.big-f.title)<=1,`frame ${f.at}: big digits ${f.big}, title ${f.title}`);
    assert.ok(Math.abs(f.drawn-f.value)<=1.5,`frame ${f.at}: the bar is drawn at ${f.drawn}, its value is ${f.value}`);
  }
  assert.ok(!frames[0].rolling,'the digits do not roll up to the value on the first frame');
  checks.push('every number is current on the first frame back');
  await delay(300);
  await check(`!('away' in document.documentElement.dataset)`,'easing is back once the page has been drawn');
  await shot('back-from-background');
  assert.deepEqual(await evaluate('bcErrors'),[]);
  console.log(`PASS: background return browser; ${checks.length} checks`);
}finally{
  writeFileSync(join(dir,'practice.log'),output);writeFileSync(join(dir,'checks.json'),JSON.stringify(checks,null,2));
  await stopBrowser(browser,socket);
  if(server?.pid && server.exitCode===null)spawnSync('taskkill',['/PID',String(server.pid),'/T','/F'],{windowsHide:true,stdio:'ignore'});
  for(const path of [join(dir,'profile'),lab])if(existsSync(path))removeProfile(path,dir);
}
