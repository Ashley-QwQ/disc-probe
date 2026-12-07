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
      {newPlan:true, name:'Two-line sample', fly:false});
    window.edit = editorActions(); window.makeBurnFile = makeBurnFile;
    document.querySelector('.holo-panel summary').click();
    if (!document.querySelector('.holo-panel').open) throw Error('The PRO-Experimental panel did not open');
    document.querySelector('[data-holo-add]').click();
  })()`);
  await until(() => evaluate('edit.state().layers.some(layer => layer.holo)'), 'Text layer was not created');
  await evaluate(`(() => {
    window.change = (selector, value, type='change') => {
      const field = document.querySelector(selector); field.value=value; field.dispatchEvent(new Event(type,{bubbles:true}));
    };
    change('.fbar [data-k=width]', '1.8', 'input');
    change('[data-holo=text]', ${JSON.stringify('HI\nOK')});
  })()`);
  await until(() => evaluate(`edit.state().layers[0].holo.text === ${JSON.stringify('HI\nOK')} && !document.querySelector('[data-holo-solve]').disabled`), 'Invalid text placement');
  await evaluate(`change('.fbar [data-k=x]', '41', 'input')`);
  assert.equal(await evaluate('edit.state().layers[0].x'), 0);
  await evaluate(`change('.fbar [data-k=x]', '0', 'input'); document.querySelector('[data-holo-solve]').click()`);
  await until(() => evaluate(`!document.querySelector('.holo-comparison img').hidden && document.querySelector('.holo-comparison img').naturalWidth > 0`), 'No prediction', 175000);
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
  await evaluate(`change('[data-holo-view]', '15', 'input'); document.querySelector('.holo-comparison').scrollIntoView({block:'center'})`);
  if (shots) {
    await mkdir(shots, {recursive:true});
    const {data} = await cdp('Page.captureScreenshot', {format:'png'});
    await writeFile(join(shots, 'holo-text-prediction.png'), Buffer.from(data, 'base64'));
  }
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
  assert.deepEqual(await evaluate('testErrors'), []);
  console.log(JSON.stringify({lit_pixels:comparison.report.lit_pixels, limit:comparison.report.brightness_limit,
    mean_error:comparison.report.lum_abs_err_rel, weak_views:comparison.report.views.flatMap((v,i)=>v.below_target?[i+1]:[]),
    progress_events:comparison.events, sectors:result.iso.sectors, channel:result.channel}));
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
