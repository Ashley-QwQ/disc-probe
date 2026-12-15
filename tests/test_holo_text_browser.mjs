import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, realpath, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, relative, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {fileURLToPath} from 'node:url';
import {devToolsPort, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const base = await realpath(tmpdir());
const temp = await mkdtemp(join(base, 'holo-browser-'));
const run = join(temp, 'results', 'sample');
const shots = process.env.DP_HOLO_SHOTS;
const defaultPreview = process.argv.includes('--default-preview');
const pending = new Map();
let server, browser, socket, seq = 0, stdout = '', stderr = '', passed = false;

async function until(probe, label, ms = 25000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const result = await probe();
    if (result) return result;
    await delay(100);
  }
  throw Error(label);
}

function cdp(method, params = {}) {
  const id = ++seq;
  const result = new Promise((ok, fail) => pending.set(id, {ok, fail}));
  socket.send(JSON.stringify({id, method, params}));
  return result;
}

async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description ?? result.exceptionDetails?.text);
  return result.result.value;
}

const press = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
async function escapeKey() {
  const key = {key:'Escape', code:'Escape', windowsVirtualKeyCode:27};
  await cdp('Input.dispatchKeyEvent', {type:'keyDown', ...key});
  await cdp('Input.dispatchKeyEvent', {type:'keyUp', ...key});
}

async function capture(name) {
  if (!shots) return;
  await mkdir(shots, {recursive:true});
  await evaluate('document.fonts.ready');
  const {data} = await cdp('Page.captureScreenshot', {format:'png'});
  await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
}

try {
  await mkdir(run, {recursive:true});
  const geo = 'results/sample/summary.json';
  await writeFile(join(run, 'summary.json'), JSON.stringify({fit:{u:38.44/.0001333, v:5.5, bit_nm_assumed:133.3, media:'dvd'}}));
  await writeFile(join(run, 'correction.json'), JSON.stringify({radius_valid_mm:[25,55], poly_in_x:[-90.1]}));
  const env = {...process.env, TEMP:temp, TMP:temp, PYTHONIOENCODING:'utf-8', PYTHONPATH:repo,
    PYTHONDONTWRITEBYTECODE:'1', DISCPROBE_HOME:temp, DISCPROBE_HOLO_SAMPLE_SECTORS:'64',
    LOCALAPPDATA:join(temp, 'local-state'), DISCPROBE_WORKERS:'1', OPENBLAS_NUM_THREADS:'1', OMP_NUM_THREADS:'1'};
  server = spawn(process.env.PYTHON ?? 'python', ['-B', '-X', 'utf8', '-m', 'discprobe', 'webui', '--new-instance',
    '--local-only', '--no-drives', '--port', '0'], {cwd:temp, env, windowsHide:true});
  server.stdout.on('data', chunk => stdout += chunk);
  server.stderr.on('data', chunk => stderr += chunk);
  const url = await until(() => {
    if (server.exitCode !== null) throw Error(stderr || stdout);
    return stdout.match(/http:\/\/127\.0\.0\.1:\d+\/home\/\?token=[\w-]+/)?.[0];
  }, 'Core did not start');
  const selected = selectBrowser();
  assert(selected.shell, 'This test requires chrome-headless-shell');
  browser = launchBrowser(selected, join(temp, 'browser'), ['--no-proxy-server', '--disable-component-update',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu:true, stdio:'ignore', env});
  const port = await devToolsPort(browser);
  const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const reply = JSON.parse(data), task = pending.get(reply.id);
    if (!task) return;
    pending.delete(reply.id);
    if (reply.error) task.fail(Error(reply.error.message)); else task.ok(reply.result);
  };
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', {width:1440, height:900, deviceScaleFactor:1, mobile:false});
  await cdp('Emulation.setEmulatedMedia', {features:[{name:'prefers-reduced-motion', value:'no-preference'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    localStorage.setItem('dp-lang','zh'); localStorage.setItem('dp-theme','dark');
    window.testErrors = [];
    window.holoRequests = [];
    const realFetch = window.fetch;
    window.fetch = async (...args) => {
      const response = await realFetch(...args);
      const path = String(args[0]);
      if (path.startsWith('/api/holo-text/') || path.startsWith('/api/jobs/') || path === '/api/run') {
        const payload = await response.clone().json().catch(() => ({}));
        holoRequests.push({path, status:response.status, job:payload.job, exit:payload.exit, error:payload.error});
      }
      return response;
    };
    addEventListener('error', event => testErrors.push(event.message));
    addEventListener('unhandledrejection', event => testErrors.push(String(event.reason)));`});
  await cdp('Page.navigate', {url});
  await until(() => evaluate(`document.documentElement?.dataset.navigation === 'ready'`), 'Home navigation did not start');
  await evaluate(`(async () => {
    const {start, editorActions, makeBurnFile} = await import('./design.js');
    const item = {kind:'disc', id:'sample', name:'DVD-R sample', s:'good', geo:${JSON.stringify(geo)}};
    start({$:id=>document.getElementById(id), lang:()=> 'zh', T:()=>({}), reduce:true, current:()=>({col:'dvd',item}),
      focusDisc:()=>null, nextWhy(){}, state:()=>({}), catalogue:()=>[item], backend:{state:async()=>({})}},
      {newPlan:true, name:${JSON.stringify(defaultPreview ? '立体字样例' : 'Two-line sample')}, fly:false});
    window.edit = editorActions(); window.makeBurnFile = makeBurnFile;
  })()`);
  assert.equal(await evaluate(`document.querySelector('[data-a=pro]').getAttribute('aria-checked')`), 'false');
  assert(await evaluate(`!document.querySelector('[data-holo-add], [data-ed-tab=holo]')`));
  await press('[data-a=pro]');
  assert(await evaluate(`!document.querySelector('[data-ed-tab=holo]')`));
  await press('[data-holo-add]');
  await until(() => evaluate('edit.state().layers.some(layer => layer.holo)'), 'Text layer was not created');
  const initial = await evaluate(`(() => {
    const {id, x, y, width, w, h} = edit.state().layers[0];
    return {id, x, y, width, height:width * h / w};
  })()`);
  assert.deepEqual({...initial, id:undefined}, {id:undefined, x:0, y:38.6, width:25, height:15});
  const holoTab = '[data-ed-tab=holo]';
  assert.equal(await evaluate(`document.querySelector('${holoTab}').getAttribute('aria-pressed')`), 'true');
  const drag = await evaluate(`(() => {
    const {cx, cy, s} = edit.editor.h.view();
    return {x:cx, y:cy + 38.6 * s, blockedX:cx + 40 * s, blockedY:cy};
  })()`);
  await cdp('Input.dispatchMouseEvent', {type:'mousePressed', x:drag.x, y:drag.y, button:'left', buttons:1, clickCount:1});
  await cdp('Input.dispatchMouseEvent', {type:'mouseMoved', x:drag.blockedX, y:drag.blockedY, button:'left', buttons:1});
  await cdp('Input.dispatchMouseEvent', {type:'mouseReleased', x:drag.blockedX, y:drag.blockedY, button:'left', clickCount:1});
  assert.deepEqual(await evaluate(`edit.state().layers.map(({x,y})=>[x,y])`), [[0,38.6]]);
  assert.match(await evaluate(`document.querySelector('.toast.on')?.textContent ?? ''`), /可用区域/);

  await evaluate(`document.querySelector('canvas.main').focus()`);
  await escapeKey();
  assert(await evaluate(`!document.querySelector('${holoTab}')`));
  await press(`.lay[data-id="${initial.id}"] .nm`);
  assert.equal(await evaluate(`document.querySelector('${holoTab}').getAttribute('aria-pressed')`), 'true');
  await press('[data-ed-tab=tone]');
  assert.equal(await evaluate(`document.querySelector('[data-ed-tab=tone]').getAttribute('aria-pressed')`), 'true');
  await press('[data-a=pro]');
  assert(await evaluate(`!document.querySelector('[data-holo-add], [data-ed-tab=holo], .holo-panel')`));
  await press('[data-a=pro]');
  assert.equal(await evaluate(`document.querySelector('${holoTab}').getAttribute('aria-pressed')`), 'true');
  await evaluate(`(() => {
    window.change = (selector, value, type='change') => {
      const field = document.querySelector(selector); field.value=value; field.dispatchEvent(new Event(type,{bubbles:true}));
    };
  })()`);
  // Use a few strokes for the full-size screenshots, so the test solves the
  // actual default footprint without spending most of its time on glyph area.
  const text = JSON.stringify(defaultPreview ? '十\n一' : 'HI\nOK');
  if (!defaultPreview) await evaluate(`change('.fbar [data-k=width]', '1.8', 'input')`);
  await evaluate(`change('[data-holo=text]', ${text})`);
  await until(() => evaluate(`edit.state().layers[0].holo.text === ${text}`), 'Text edit did not apply');
  await until(() => evaluate(`!document.querySelector('[data-holo-solve]').disabled`), 'Invalid text placement');
  await evaluate(`change('.fbar [data-k=x]', '41', 'input')`);
  assert.equal(await evaluate('edit.state().layers[0].x'), 0);
  await evaluate(`change('.fbar [data-k=x]', '0', 'input'); document.querySelector('[data-holo-solve]').click()`);
  await until(() => evaluate(`!document.querySelector('.holo-comparison img').hidden && document.querySelector('.holo-comparison img').naturalWidth > 0`), 'No prediction', defaultPreview ? 720000 : 175000);
  const comparison = await evaluate(`(async () => {
    const image = document.querySelector('.holo-comparison img');
    const job = new URL(image.src).pathname.split('/')[3];
    const state = await (await fetch('/api/jobs/' + job)).json();
    return {report:state.result.report, events:state.events.filter(event=>event.type==='progress').length,
      target:document.querySelector('.holo-comparison canvas').width, prediction:image.naturalWidth};
  })()`);
  assert.equal(comparison.report.views.length, 16);
  assert(comparison.report.lit_pixels > 0 && comparison.report.brightness_limit > 0 && comparison.events >= 3);
  assert.equal(comparison.target, comparison.prediction);
  const view = defaultPreview ? 12 : 15;
  await evaluate(`change('[data-holo-view]', '${view}', 'input')`);
  await until(() => evaluate(`(() => {
    const image = document.querySelector('.holo-comparison img');
    return image.src.endsWith('/${view}') && image.complete && image.naturalWidth > 0;
  })()`), 'Right-column prediction did not load');
  const panel = await evaluate(`(() => {
    const img = document.querySelector('.holo-comparison img'), col = document.querySelector('.col-r');
    return {width:img.clientWidth, height:img.clientHeight, col:col.clientWidth,
      visible:img.getBoundingClientRect().bottom <= col.getBoundingClientRect().bottom,
      expandAbove:document.querySelector('[data-holo-expand]').getBoundingClientRect().bottom < img.getBoundingClientRect().top};
  })()`);
  assert(panel.width / panel.col > .85 && panel.height > 60 && panel.visible && panel.expandAbove);
  await capture('holo-text-prediction');

  await evaluate(`document.querySelector('[data-holo-expand]').focus()`);
  await press('[data-holo-expand]');
  await until(() => evaluate(`(() => {
    const dlg = document.querySelector('.holo-dialog'), img = dlg.querySelector('img');
    return dlg.open && img.complete && img.naturalWidth > 0;
  })()`), 'Expanded prediction did not load');
  const modal = await evaluate(`(() => {
    const dlg = document.querySelector('.holo-dialog'), cv = document.querySelector('.cv');
    return {width:dlg.clientWidth, img:dlg.querySelector('img').clientWidth, canvas:cv.clientWidth,
      count:dlg.querySelectorAll('.holo-comparison figure').length, focused:document.activeElement.hasAttribute('data-holo-close')};
  })()`);
  assert.equal(modal.count, 2);
  assert(modal.focused && modal.width / modal.canvas > .95 && modal.img > panel.width * 1.5);
  assert.match(await evaluate(`document.querySelector('.holo-dialog').textContent`), /模型预测，不是照片/);
  await capture('holo-text-expanded');
  await evaluate(`change('.holo-dialog [data-holo-view]', '0', 'input')`);
  assert.equal(await evaluate(`document.querySelector('[data-holo-view]').value`), '0');
  await press('.holo-dialog [data-holo-play]');
  await until(() => evaluate(`+document.querySelector('.holo-dialog [data-holo-view]').value > 0`), 'Expanded playback did not move');
  await evaluate(`change('.holo-dialog [data-holo-view]', '15', 'input')`);
  await until(() => evaluate(`+document.querySelector('.holo-dialog [data-holo-view]').value < 15`), 'Expanded playback did not reverse');
  // left alone it stops by itself after three rounds (about 15 s)
  const playing = await evaluate(`document.querySelector('.holo-dialog [data-holo-play]').textContent`);
  await until(() => evaluate(`document.querySelector('.holo-dialog [data-holo-play]').textContent !== ${JSON.stringify(playing)}`), 'Expanded playback did not stop by itself', 40000);
  const rest = await evaluate(`document.querySelector('.holo-dialog [data-holo-view]').value`);
  await delay(600);
  assert.equal(await evaluate(`document.querySelector('.holo-dialog [data-holo-view]').value`), rest);
  await escapeKey();
  assert(await evaluate(`!document.querySelector('.holo-dialog').open && document.activeElement.hasAttribute('data-holo-expand')`));
  assert.equal(await evaluate(`edit.state().selected`), initial.id);
  await press('.holo-panel > [data-holo-preview] canvas');
  assert(await evaluate(`document.querySelector('.holo-dialog').open`));
  await press('[data-holo-close]');
  assert(await evaluate(`!document.querySelector('.holo-dialog').open`));

  await cdp('Emulation.setDeviceMetricsOverride', {width:375, height:800, deviceScaleFactor:1, mobile:false});
  await press('.ed-panel-picker [data-panel=tone]');
  await press(holoTab);
  await press('[data-holo-expand]');
  assert(await evaluate(`(() => {
    const dlg = document.querySelector('.holo-dialog'), box = dlg.getBoundingClientRect();
    return dlg.open && box.left >= 0 && box.right <= innerWidth && dlg.scrollWidth <= dlg.clientWidth;
  })()`));
  await cdp('Emulation.setEmulatedMedia', {features:[{name:'prefers-reduced-motion', value:'reduce'}]});
  await evaluate(`change('.holo-dialog [data-holo-view]', '8', 'input')`);
  assert(await evaluate(`document.querySelector('.holo-dialog [data-holo-play]').disabled`));
  await press('[data-holo-close]');
  await cdp('Emulation.setDeviceMetricsOverride', {width:1440, height:900, deviceScaleFactor:1, mobile:false});
  let exported;
  if (!defaultPreview) {
    const result = await evaluate(`(async () => {
      const iso = await makeBurnFile();
      const result = await (await fetch('/api/jobs/' + iso.job)).json();
      const works = await (await fetch('/api/works')).json();
      const recover = await (await fetch('/api/image-job?job=' + iso.job)).json();
      return {iso, channel:result.result.channels, works, recover};
    })()`);
    assert.equal(result.iso.sectors, 64);
    assert(result.channel.design_frames > 0 && result.channel.sample_lbas.length > 0);
    assert(result.channel.baseline_dsv_max <= 100);
    assert.match(JSON.stringify(result.works), /iso_ready/);
    assert.equal(result.recover.phase, 'ready');
    assert.equal(result.recover.iso.grating, true);
    const mixed = await evaluate(`(async () => {
      const doc = JSON.parse(await edit.projectText());
      const ordinary = {id:'ordinary', kind:'image', name:'Ordinary picture', width:4, height:3, x:-38.5, y:0,
        shape:{type:'rectangle'}, visible:true};
      doc.layers.push(ordinary, {...ordinary, id:'first', name:'First', group:'flip', x:38.5, angle:6},
        {...ordinary, id:'second', name:'Second', group:'flip', x:39.5, angle:0});
      doc.groups = [{id:'flip', name:'Flip', mode:'grating', effect:'flip', axis:'x'}];
      await edit.openProject(new File([JSON.stringify(doc)], 'Mixed sample.discdesign', {type:'application/json'}));
      const iso = await makeBurnFile();
      const info = await (await fetch('/api/iso?path=' + encodeURIComponent(iso.path))).json();
      return {sectors:iso.sectors, view:info.grating_view};
    })()`);
    assert.equal(mixed.sectors, 64);
    assert.deepEqual(mixed.view.views.map(view => view.angle_deg), [0, 6]);
    exported = {sectors:result.iso.sectors, channel:result.channel, mixed};
  }
  assert.deepEqual(await evaluate('testErrors'), []);
  console.log(JSON.stringify({defaultPlacement:initial, panel, modal, lit_pixels:comparison.report.lit_pixels, limit:comparison.report.brightness_limit,
    mean_error:comparison.report.lum_abs_err_rel, weak_views:comparison.report.views.flatMap((v,i)=>v.below_target?[i+1]:[]),
    progress_events:comparison.events, ...exported}));
  passed = true;
} catch (error) {
  await writeFile(join(temp, 'core.log'), `${stdout}\n${stderr}`);
  if (socket?.readyState === WebSocket.OPEN) {
    try { console.error(await evaluate(`({errors:window.testErrors, requests:window.holoRequests?.slice(-5),
      status:document.querySelector('[data-holo-status]')?.textContent, image:document.querySelector('.holo-comparison img')?.getAttribute('src'),
      notices:[...document.querySelectorAll('[role=alert], .editor-toast')].map(n=>n.textContent)})`)); } catch {}
  }
  throw Error(`3D text browser run retained in ${temp}`, {cause:error});
} finally {
  await stopBrowser(browser, socket);
  if (server?.exitCode === null) {
    const ended = once(server, 'exit');
    server.kill();
    await ended;
  }
  const path = relative(base, await realpath(temp));
  if (passed && /^holo-browser-[^/\\]+$/.test(path)) await rm(temp, {recursive:true, force:true, maxRetries:5});
}
