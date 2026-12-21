import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {test} from 'node:test';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const baseline = process.env.WEB_ERRORS_BASELINE === '1';
const snapshot = process.env.WEB_ERRORS_SHOTS;
const old = path => execFileSync('git', ['show', `a58ee13:discprobe/web${path}`], {encoding:'utf8'});
const index = await readFile(new URL('../discprobe/web/home/index.html',import.meta.url),'utf8');
const fixture = index.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g,'')
  .replace('<head>','<head><base href="/home/">')
  .replace('</body>','<script type="module" src="/fixture.mjs"></script></body>');

const failures = {
  generation: ['invalid effect', '特效设置无效。', '重新选择特效', 'The effect settings are invalid.', 'Choose the effect again'],
  preflight: ['not an ISO in iso/', '找不到可以刻录的镜像', '回到预览，重新生成刻录文件', 'The burn image is missing', 'Return to Preview and make the burn file again'],
  photo: ['photos must be a nonempty list of photo ids', '照片数量或选择有问题。', '选 1–100 张', 'The photo count or selection is invalid.', 'Select 1–100 photos'],
};

const harness = `
  import * as design from './home/design.js';
  import * as burn from './home/burn.js';
  import * as backend from './home/api.js';
  import {photoPage} from './home/photocal.js';
  const params = new URLSearchParams(location.search);
  const lang = params.get('lang'), scenario = params.get('scenario');
  const root = document.documentElement;
  Object.assign(root.dataset,{lang,theme:'light',motion:'off',handshake:'fixture'});
  root.lang = lang === 'zh' ? 'zh-CN' : 'en';
  const item = {id:'batch',name:'Lab DVD-R',kind:'batch',s:'good',geo:'results/batch',sectors:2295104,
    measured_mm:[24,58], media:'dvd'};
  const api = {$:id=>document.getElementById(id),lang:()=>lang,T:()=>({}),current:()=>({col:'dvd',item}),
    catalogue:()=>[item],reduce:true,backend,nextWhy(){},placeDisc(){},setTray(){},setBack(){},focusDisc(){},
    selectedDrive:()=>null,state:()=>({})};
  const args = {generation:'/api/compose',preflight:'/api/burn-check',photo:'/api/run'};
  const original = window.fetch;
  window.fetch = async (resource, options) => {
    const response = await original(resource,options);
    if (resource !== args[scenario]) return response;
    window.failureReached = true;
    const status = scenario === 'generation' ? 500 : 400;
    return new Response(await response.text(),{status,headers:response.headers});
  };
  const art=document.createElement('canvas'); art.width=art.height=96;
  const ctx=art.getContext('2d');
  ctx.fillStyle='#e4dfd7';ctx.fillRect(0,0,96,96);
  ctx.fillStyle='#4c4340';ctx.beginPath();ctx.arc(48,48,37,0,Math.PI*2);ctx.fill();
  const photo=art.toDataURL();
  if (scenario === 'generation') {
    design.start(api,{fly:false,newPlan:true});
    const blob = await new Promise(resolve=>art.toBlob(resolve));
    await design.editorActions().importFiles([new File([blob],'test.png',{type:'image/png'})]);
    document.getElementById('next').click();
    for (let i=0;i<100 && root.dataset.mode!=='preview';i++) await new Promise(r=>setTimeout(r,25));
    document.querySelector('.pv [data-v="design"]').click();
    document.getElementById('next').click();
  } else if (scenario === 'preflight') {
    burn.start(api,{media:'dvd',preflight:true,iso:{path:'iso/test.iso',bytes:2048000,sectors:1000},drive:{id:'X:'},
      recheck:()=>backend.request('/api/burn-check',{action:'burn',media:'dvd',drive:'X:',args:{iso:'iso/test.iso'}})});
  } else {
    root.dataset.mode='photo';
    const host = document.createElement('main');
    document.querySelector('header').after(host);
    const page = photoPage(host,{lang,photos:[{id:'p-one',src:photo,name:'test.png'}],
      onUse:()=>backend.run({action:'photo',media:'dvd',args:{run:'results/batch',photos:['p-one']}})});
    await page.ready;
    await page.use();
  }
  window.fixtureReady = true;
`;

test('generation, preflight and photo-read failures explain what to do in both languages', {timeout:100000}, async () => {
  const browser = selectBrowser();
  assert.ok(browser.shell,'Use chrome-headless-shell');
  const parent = await mkdtemp(join(tmpdir(),'web-errors-browser-'));
  const profile = join(parent,'profile');
  await mkdir(profile);
  if (snapshot) await mkdir(snapshot,{recursive:true});
  const json = value => ['application/json',JSON.stringify(value)];
  const routes = new Map([
    ['/fixture',['text/html; charset=utf-8',fixture]],
    ['/fixture.mjs',['text/javascript; charset=utf-8',harness]],
    ['/api/state',json({})],
    ['/api/compose',json({error:failures.generation[0], ...(baseline ? {} : {detail:'executable diagnostic'})})],
    ['/api/burn-check',json({error:failures.preflight[0]})],
    ['/api/run',json({error:failures.photo[0]})],
  ]);
  if (baseline) {
    for (const file of ['/home/design.js','/home/preview.js','/home/burn.js','/home/burn-preflight.js','/home/photocal.js','/home/api.js'])
      routes.set(file,['text/javascript',old(file)]);
  }
  const server = await serveBrowserFixture(routes);
  const child = launchBrowser(browser,profile,['--mute-audio','--no-sandbox',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--remote-debugging-port=0','about:blank'],
    {disableGpu:true,stdio:'ignore'});
  let socket;
  try {
    let port;
    for (let i=0;i<100 && !port;i++) {
      port = (await readFile(devToolsPortFile(child),'utf8').catch(()=> '')).split(/\r?\n/)[0];
      if (!port) await delay(50);
    }
    assert.ok(port,'Browser started');
    const [page] = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await once(socket,'open');
    let seq = 0;
    const pending = new Map();
    socket.onmessage = ({data}) => {
      const {id,error,result} = JSON.parse(data);
      pending.get(id)?.(error,result);
    };
    const cdp = (method,params={}) => new Promise((resolve,reject) => {
      const id = ++seq;
      const timer = setTimeout(()=>{pending.delete(id);reject(Error(method+' timed out'));},10000);
      pending.set(id,(error,result)=>{
        clearTimeout(timer);pending.delete(id);
        if (error) reject(Error(error.message)); else resolve(result);
      });
      socket.send(JSON.stringify({id,method,params}));
    });
    const run = async expression => {
      const result = await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
      assert.ok(!result.exceptionDetails,result.exceptionDetails?.exception?.description);
      return result.result.value;
    };
    const selectors = {generation:'.pv-err',preflight:'.burn-medium > p',photo:'.pc-message'};
    await cdp('Page.enable');
    await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
    for (const lang of ['zh','en']) {
      for (const [scenario,[raw,zh,nextZh,en,nextEn]] of Object.entries(failures)) {
        const path = `/fixture?scenario=${scenario}&lang=${lang}`;
        await cdp('Page.navigate',{url:server.origin+path});
        const select = `document.querySelector(${JSON.stringify(selectors[scenario])})`;
        let ready;
        for (let i=0;i<150 && !ready;i++) {
          ready = await run(`location.pathname+location.search===${JSON.stringify(path)} && window.fixtureReady && window.failureReached && !!${select}?.textContent.trim()`);
          if (!ready) await delay(50);
        }
        assert.ok(ready,`${lang} ${scenario} reached the mocked failure`);
        const before = await run(`${select}.innerText`);
        if (baseline) {
          if (scenario === 'generation') assert.equal(before,lang === 'zh' ? '生成失败。' : raw);
          else assert.equal(await run(`!!${select}.querySelector('details')`),false);
        } else {
          assert.ok(before.includes(lang === 'zh' ? zh : en),before);
          assert.ok(before.includes(lang === 'zh' ? nextZh : nextEn),before);
          assert.ok(!before.includes(raw),before);
          const details = select + '.querySelector(".dp-error-detail")';
          assert.equal(await run(`${details}.open`),false);
          assert.equal(await run(`${details}.querySelector("summary").textContent`),lang === 'zh' ? '详情' : 'Details');
          await run(`${details}.querySelector("summary").click()`);
          assert.equal(await run(`${details}.open`),true);
          assert.equal(await run(`${details}.lastElementChild.textContent`),
            scenario === 'generation' ? `${raw}\nexecutable diagnostic` : raw);
        }
        if (snapshot) {
          await run(`${select}.scrollIntoView({block:'nearest'})`);
          const shot = await cdp('Page.captureScreenshot',{format:'png'});
          await writeFile(join(snapshot,`${baseline?'before':'after'}-${lang}-${scenario}.png`),Buffer.from(shot.data,'base64'));
        }
      }
    }
  } finally {
    await stopBrowser(child,socket);
    await server.close();
    removeProfile(profile,parent);
  }
});
