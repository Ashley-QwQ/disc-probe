import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as wait} from 'node:timers/promises';
import {test} from 'node:test';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const index = await readFile(new URL('../discprobe/web/home/index.html', import.meta.url),'utf8');
const item = {id:'batch',name:'测试盘批次',kind:'batch',s:'good',geo:'results/batch',sectors:2295105};
const fixture = index.replace('data-handshake="pending"','data-handshake="fixture" data-motion="off" data-theme="light"')
  .replace(/<script\b[^>]*>[\s\S]*?<\/script>/g,'').replace('<head>','<head><base href="/home/">')
  .replace('</body>',`<script type="module">
    import * as design from './design.js';
    const item=${JSON.stringify(item)};
    design.start({$:id=>document.getElementById(id),lang:()=> 'zh',T:()=>({}),current:()=>({col:'dvd',item}),
      catalogue:()=>[item],focusDisc:()=>null,reduce:true,nextWhy(){},state:()=>({})},{fly:false,newPlan:true});
    window.actions=design.editorActions();
    window.field=(key,value)=>{
      const field=document.querySelector('[data-ed="'+key+'"]');
      field.value=value;field.dispatchEvent(new Event('input',{bubbles:true}));
      document.querySelector('#ed-colour-panel [data-ed-action="fill"]').click();
      return document.getElementById('ed-fill-error-'+key).textContent;
    };
  </script></body>`);

test('editor limits are visible and repairable in the real editor', {timeout:60000}, async () => {
  const browser = selectBrowser();
  assert.ok(browser.shell,'Use chrome-headless-shell for this fixture');
  const parent = await mkdtemp(join(tmpdir(),'web-limits-browser-'));
  const profile = join(parent,'profile');
  const server = await serveBrowserFixture(new Map([
    ['/fixture', ['text/html; charset=utf-8', fixture]],
    ['/api/catalogue', ['application/json', JSON.stringify({dvd:[item]})]],
    ['/api/template', ['application/json', JSON.stringify({code:'template_capacity',
      requested_sectors:2295105, capacity_sectors:2295104})]],
  ]));
  const child = launchBrowser(browser,profile,['--mute-audio','--no-sandbox',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--remote-debugging-port=0','about:blank'],
    {disableGpu:true,stdio:'ignore'});
  let socket;
  try {
    let port;
    for (let i=0;i<100 && !port;i++) {
      port=(await readFile(devToolsPortFile(child),'utf8').catch(()=> '')).split(/\r?\n/)[0];
      if(!port)await wait(50);
    }
    assert.ok(port,'Browser started');
    const [page]=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    socket=new WebSocket(page.webSocketDebuggerUrl);
    await once(socket,'open');
    let seq=0;
    const pending=new Map();
    socket.onmessage=({data})=>{
      const {id,error,result}=JSON.parse(data);
      if(id)pending.get(id)?.(error,result);
    };
    const cdp=(method,params={})=>new Promise((resolve,reject)=>{
      const id=++seq;
      const timer=setTimeout(()=>{pending.delete(id);reject(Error(method+' timed out'));},10000);
      pending.set(id,(error,result)=>{
        clearTimeout(timer);pending.delete(id);
        if(error)reject(Error(error.message));else resolve(result);
      });
      socket.send(JSON.stringify({id,method,params}));
    });
    const run=async body=>{
      const r=await cdp('Runtime.evaluate',{expression:`(async()=>{${body}})()`,awaitPromise:true,returnByValue:true});
      assert.ok(!r.exceptionDetails,r.exceptionDetails?.exception?.description);
      return r.result.value;
    };
    const until=async expression=>{
      for(let i=0;i<100;i++){
        if(await run(`return !!(${expression})`))return;
        await wait(50);
      }
      assert.fail(expression);
    };
    const capture=async name=>{
      if(!process.env.WEB_LIMITS_SHOTS)return;
      const result=await cdp('Page.captureScreenshot',{format:'png'});
      await writeFile(join(process.env.WEB_LIMITS_SHOTS,name+'.png'),Buffer.from(result.data,'base64'));
    };
    await cdp('Page.enable');
    await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
    await cdp('Page.navigate',{url:server.origin+'/fixture'});
    await until("window.actions?.editor?.rigState==='ready' && actions.editor.palette");
    await run(`
      const {editor:e}=actions;
      const canvas=document.createElement('canvas');canvas.width=canvas.height=64;
      canvas.getContext('2d').fillRect(0,0,64,64);
      const blob=await new Promise(resolve=>canvas.toBlob(resolve));
      await actions.importFiles([new File([blob],'图层.png',{type:'image/png'})]);
      e.setRig({phone:'iphone17pro',height:'21'});e.showTab('colour');
      const s=actions.state();
      const def={tool:'rectangle',a:[-50,-30],b:[-30,10]};
      s.maskGrid={width:1,height:1,cell_mm:120,left_mm:-60,top_mm:-60};
      e.select(def);const first=s.activeMask;
      e.select(def);
      if(s.selections.length!==1)throw Error('replaced temporary mask remains');
      actions.undo();
      if(s.activeMask!==first)throw Error('undo did not restore the earlier mask');
      s.selections=Array.from({length:255},(_,i)=>({id:'m'+i,name:'选区 '+(i+1),bits:'AQ==',named:true}));
      s.activeMask=s.selections[0].id;e.left();
      document.querySelector('.ed-selections').scrollIntoView({block:'start'});
    `);
    assert.match(await run("return document.querySelector('.ed-selections .note').textContent"),/还可添加 1 个选区/);
    await capture('b04-selection-limit-zh');
    await run(`
      const s=actions.state(),e=actions.editor;
      s.selections=[];s.activeMask=null;
      s.assignments=Array.from({length:1024},(_,i)=>({id:'f'+i,layer:s.selected,material:'background'}));
      e.options.target='layer';e.left();e.right();
      document.querySelector('.ed-fill-list').scrollIntoView({block:'center'});
    `);
    assert.match(await run("return document.querySelector('.ed-selections').innerText"),/还可添加 0 条填充/);
    await capture('b05-fill-limit-zh');
    await run(`
      document.querySelector('.ed-fill-list').open=true;
      document.querySelector('[data-ed-action=delete-fill]').click();
      if(actions.state().assignments.length!==1023)throw Error('fill was not removed');
      actions.state().assignments=[];actions.editor.left();
      document.querySelector('[data-ed-choice=fillKind][data-value=effect]').click();
    `);
    assert.match(await run("return field('y1','151')"),/手机起点.*0–150/);
    await capture('b06-effect-range-zh');
    assert.match(await run(`
      document.querySelector('[data-ed-choice=fillKind][data-value=pattern]').click();
      return field('pitch_mm','51');
    `),/间距.*50/);
    await capture('b07-pattern-pitch-zh');
    assert.match(await run(`
      const pitch=document.querySelector('[data-ed=pitch_mm]');pitch.value=5;
      pitch.dispatchEvent(new Event('input',{bubbles:true}));
      return field('angle_deg','361');
    `),/旋转.*-360–360/);
    await capture('b08-pattern-angle-zh');
    assert.equal(await run('return actions.state().assignments.length'),0);
    await run(`
      const work=JSON.parse(await actions.projectText());
      work.maskGrid={width:2401,height:1,cell_mm:.2,left_mm:-60,top_mm:-60};
      work.selections=[{id:'m',name:'损坏的选区',bits:'AQ=='}];
      work.assignments=[{layer:work.layers[0].id,selection:'m',material:'background'},{selection:'missing',material:'background'}];
      await actions.openProject(new File([JSON.stringify(work)],'旧作品.discdesign'));
      document.querySelector('.ed-import-issues').scrollIntoView({block:'center'});
    `);
    assert.equal(await run('return actions.state().layers.length'),1);
    const notice=await run("return document.querySelector('.ed-import-issues').innerText");
    assert.match(notice,/蒙版网格无效.*2400/);
    assert.match(notice,/填充须且只能指向一个现有图层或选区/);
    await capture('b12-b13-import-repair-zh');
    await run(`
      document.querySelector('[data-ed-action=delete-issues]').click();
      if(document.querySelector('.ed-import-issues'))throw Error('issues still visible');
      actions.undo();
      if(!document.querySelector('.ed-import-issues'))throw Error('undo did not restore issues');
      document.querySelector('[data-ed-action=delete-issues]').click();
      const options=document.querySelector('.template-options');options.open=true;
      const original=window.fetch;
      window.fetch=async (...args)=>{
        const result=await original(...args);
        return args[0]==='/api/template'?new Response(await result.text(),{status:400}):result;
      };
      options.querySelector('button[data-a=template]').click();
    `);
    await until("document.querySelector('.toast.on')?.textContent.includes('2,295,105')");
    assert.match(await run("return document.querySelector('.toast').textContent"),/测试盘批次.*2,295,105.*2,295,104.*盘库/);
    await capture('b16-template-capacity-zh');
  } finally {
    await stopBrowser(child,socket);
    await server.close();
    removeProfile(profile,parent);
  }
});
