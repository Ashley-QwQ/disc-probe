import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const before = process.env.EDITOR_BW_PHASE === 'before';
const output = process.env.EDITOR_BW_SHOTS;
const chosen = selectBrowser();
assert.ok(chosen.shell, 'This test requires chrome-headless-shell');
const html = (await readFile(new URL('../discprobe/web/home/index.html', import.meta.url), 'utf8'))
  .replace('data-handshake="pending"', 'data-handshake="fixture" data-theme="light"')
  .replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '');
const fixture = await serveBrowserFixture(new Map([['/home/editor-bw-fixture.html', ['text/html; charset=utf-8', html]]]));
const directory = await mkdtemp(join(tmpdir(), 'editor-bw-'));
let browser, socket, sequence = 0;
const pending = new Map();

async function waitFor(probe, description) {
  const until = Date.now() + 30000;
  while (Date.now() < until) {
    const value = await probe();
    if (value) return value;
    await delay(50);
  }
  assert.fail('Timed out waiting for ' + description);
}

function cdp(method, params = {}) {
  const id = ++sequence;
  const reply = new Promise((resolve, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(Error(method)); }, 30000);
    pending.set(id, message => {
      clearTimeout(timeout);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    });
  });
  socket.send(JSON.stringify({id, method, params}));
  return reply;
}

async function run(expression) {
  const result = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}

const ready = expression => waitFor(() => run(expression), expression);
const click = selector => run(`document.querySelector(${JSON.stringify(selector)}).click()`);
async function touch(selector) {
  // On a busy machine the bar may still be drawing when the previous step returns.
  await ready(`!!document.querySelector(${JSON.stringify(selector)})`);
  const hit = await run(`(() => {
    const element=document.querySelector(${JSON.stringify(selector)}), r=element.getBoundingClientRect();
    return {x:r.x+r.width/2,y:r.y+r.height/2,full:[r.top+1,r.bottom-1].every(y=>element.contains(document.elementFromPoint(r.x+r.width/2,y)))};
  })()`);
  assert.ok(hit.full, `${selector} must be fully reachable`);
  await cdp('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:hit.x,y:hit.y}]});
  await cdp('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
}
async function shot(name) {
  if (!output) return;
  await run('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))');
  const {data} = await cdp('Page.captureScreenshot', {format:'png'});
  await writeFile(join(output, `${before ? 'before' : 'after'}-${name}.png`), Buffer.from(data,'base64'));
}

async function editor(width, height, lang) {
  await cdp('Emulation.setDeviceMetricsOverride', {width,height,deviceScaleFactor:1,mobile:width===390});
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:width===390});
  await cdp('Page.navigate', {url:fixture.origin + '/home/editor-bw-fixture.html?' + lang});
  await ready(`location.search === '?${lang}' && document.readyState === 'complete'`);
  await run(`(async () => {
    const {start, editorActions} = await import('./design.js');
    window.lampDocs = []; window.lampFrames = [];
    const post = Worker.prototype.postMessage;
    Worker.prototype.postMessage = function(message, ...args) {
      if (message.type === 'doc' && message.document?.materials) {
        if (!lampDocs.length) this.addEventListener('message', e => {
          if (e.data.type === 'frame') lampFrames.push(e.data);
        });
        lampDocs.push(message.document);
      }
      return post.call(this, message, ...args);
    };
    const item = {kind:'unset', name:'DVD-R', s:'none'};
    start({$:id=>document.getElementById(id),lang:()=> '${lang}',T:()=>({}),reduce:true,
      current:()=>({col:'dvd',item}),focusDisc:()=>null,nextWhy(){},state:()=>({})},
      {newPlan:true, name:'${lang === 'zh' ? '黑白剪影' : 'Silhouette'}', fly:false, noDisc:true, batchDeferred:true});
    window.actions = editorActions();
    const art = document.createElement('canvas'); art.width = art.height = 120;
    const g = art.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0,0,120,120);
    g.fillStyle = '#141414'; g.beginPath(); g.moveTo(15,120); g.lineTo(54,0); g.lineTo(103,0); g.lineTo(63,120); g.fill();
    g.fillStyle = '#aaa'; g.beginPath(); g.arc(91,83,24,0,2*Math.PI); g.fill();
    const file = new File([await new Promise(r=>art.toBlob(r))],'silhouette.png',{type:'image/png'});
    await actions.importFiles([file]);
    await document.fonts.ready;
  })()`);
  await ready('actions.editor.palette && actions.state().layers.length === 1 && !document.querySelector("#next").disabled');
}

try {
  if (output) await mkdir(output, {recursive:true});
  browser = launchBrowser(chosen, join(directory,'profile'), ['--mute-audio','--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1',
    '--remote-debugging-port=0','about:blank'], {disableGpu:true,stdio:'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser),'utf8').catch(()=> '')).match(/^\d+/)?.[0], 'DevTools port');
  const tabs = await fetch('http://127.0.0.1:' + port + '/json/list').then(r=>r.json());
  socket = new WebSocket(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
  await once(socket,'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  };
  await cdp('Page.enable');

  await editor(1440,900,'zh');
  await click('[data-ed-tool="rectangle"]');
  await run(`(() => {
    const e=actions.editor;
    e.select({tool:'rectangle',a:[23,10],b:[39,26]});
    const material=actions.state().materials.find(m=>m.spec.length>2);
    e.mutate(()=>actions.state().assignments.push({id:'manual-colour',selection:actions.state().activeMask,material:material.id}));
    if (${before}) e.showTab('colour');
  })()`);
  await shot('zh-1440-selection');
  if (!before) {
    await ready('actions.editor.rigData');
    await run(`actions.editor.setRig({phone:'iphone17pro',height:'21'}); actions.editor.showTab('colour');`);
    await click('.ed-all [data-ed-material="background"]');
    assert.equal(await run('document.querySelector(".ed-material-detail p").textContent'), 'B9');
    await click('#ed-colour-panel [data-ed-action="fill"]');
    assert.equal(await run('actions.state().assignments.at(-1).material'), 'background');
    await run('actions.undo(); actions.undo();');
    assert.equal(await run('actions.state().assignments.length'), 1);
  }
  if (!before) {
    // pure black and white is one button in Tone, and back again
    await run(`(() => { const s = actions.state(); s.selected = s.layers[0].id; actions.editor.showTab('tone'); })()`);
    assert.equal(await run('!!document.querySelector("[data-tone=dither]")'), true);
    await click('[data-ed-action="tone-pure"]');
    assert.equal(await run('actions.state().layers[0].tone.dither'), 'threshold');
    assert.equal(await run('!!document.querySelector("[data-tone=dither], [data-tone=strength]")'), false);
    assert.equal(await run('document.querySelector("[data-ed-action=tone-pure]").getAttribute("aria-pressed")'), 'true');
  }
  await click('#next');
  await ready(`document.documentElement.dataset.mode === 'preview' && lampFrames.some(f=>f.fine)`);
  if (!before) assert.match(await run('document.querySelector(".ws.pv").textContent'), /刻成深浅两种纹理，纯黑白/);
  await shot('zh-1440-lamp');
  if (!before) {
    assert.deepEqual(await run('[...new Set(lampDocs.at(-1).materials.map(m=>m.spec))].sort()'), ['A5','B9']);
    assert.equal(await run('lampFrames.find(f=>f.fine).backend'), 'cpu');
    assert.match(await run('document.querySelector(".pv .cv-note").textContent'), /黑白/);
    await click('[data-a="experimental"]');
    await ready('lampDocs.at(-1).materials.some(m=>m.spec.length>2)');
    assert.doesNotMatch(await run('document.querySelector(".pv .cv-note").textContent'), /黑白/);
    await click('[data-a="experimental"]');
    await ready('lampDocs.at(-1).materials.every(m=>["A5","B9"].includes(m.spec))');
  }

  await editor(390,844,'en');
  await shot('en-390-editor');
  if (!before) {
    await touch('.fbar [data-a="more"]');            // the phone's bar keeps the fills under "More actions"
    await touch('.fbar [data-ed-tone-fill="dark"]');
    assert.equal(await run('actions.state().assignments[0].layer'), await run('actions.state().selected'));
    await run('actions.undo()');
    await touch('[data-ed-tool="pan"]');
    await ready('actions.state().tool === "pan"');
    await click('[data-ed-tool="rectangle"]');
    await run(`actions.editor.select({tool:'rectangle',a:[23,10],b:[39,26]})`);
    await touch('.ed-options [data-ed-tone-fill="light"]');
    await touch('.ed-options [data-ed-tone-fill="dark"]');
    const result = await run(`(() => {
      const s=actions.state();
      return {rig:actions.editor.rigOpen(), fits:document.scrollingElement.scrollWidth===390,
        fills:s.assignments.map(a=>[a.selection===s.activeMask,s.materials.find(m=>m.id===a.material).spec])};
    })()`);
    assert.deepEqual(result,{rig:false,fits:true,fills:[[true,'B9'],[true,'A5']]});
    await shot('en-390-selection');
  }
  console.log(before ? 'Baseline screenshots captured' : 'PASS two direct fills without a rig, lamp mode switches and 390 px Hand touch');
} finally {
  await stopBrowser(browser,socket);
  await fixture.close();
  removeProfile(directory,tmpdir());
}
