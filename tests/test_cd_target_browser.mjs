// Follow the Windows CD route in the real WebUI. Only Disc Lab performs the writes.
import assert from 'node:assert/strict';
import {execFile, spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {delimiter, join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {promisify} from 'node:util';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';

const chosen = selectBrowser();
assert.ok(chosen.shell, 'Use chrome-headless-shell');
const root = resolve(import.meta.dirname, '..');
const base = await mkdtemp(join(tmpdir(), 'cd-target-browser-'));
const lab = join(base, 'lab');
const shots = process.env.CD_TARGET_SHOTS;
// Opt-in network evidence: the server's connection events and Chrome's net log (cookies stripped).
const netlog = process.env.CD_TARGET_NETLOG;
const python = process.env.PYTHON ?? 'python';
const env = {...process.env, TEMP:base, TMP:base, DISCLAB_BURN_TIME:'quick', DISCPROBE_WORKERS:'2',
  PYTHONDONTWRITEBYTECODE:'1', PYTHONIOENCODING:'utf-8'};
const exec = promisify(execFile);
const labCli = (...args) => exec(python, ['-X', 'utf8', '-B', '-m', 'disclab', ...args],
  {cwd:root, env, windowsHide:true, timeout:90000});
const pending = new Map();
let browser, socket, server, port, seq = 0, transcript = '';

function cdp(method, params = {}) {
  const id = ++seq;
  const result = new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error(`CDP timed out: ${method}`)); }, 15000);
    pending.set(id, {resolve, reject, timer});
  });
  socket.send(JSON.stringify({id, method, params}));
  return result;
}
async function js(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}
async function waitFor(probe, label, timeout = 45000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await probe();
    if (value) return value;
    await delay(100);
  }
  const context = socket ? await js(`({text:document.body?.innerText.slice(-2200), errors:window.cdErrors,
    next:document.querySelector('#next')?.outerHTML,
    requests:performance.getEntriesByType('resource').filter(r=>r.name.includes('/api/iso') || r.name.includes('/api/burn-command')).map(r=>r.name)})`).catch(() => '') : '';
  throw Error(`${label}\n${JSON.stringify(context)}\n${transcript}`);
}
const selector = css => `document.querySelector(${JSON.stringify(css)})`;
const click = css => js(`${selector(css)}.click()`);
const text = css => js(`${selector(css)}?.textContent ?? ''`);
const until = (expression, label, ms) => waitFor(() => js(expression), label, ms);
const nextIs = (label, ms) => until(`!document.querySelector('#next')?.disabled &&
  document.querySelector('#next-text')?.textContent === ${JSON.stringify(label)}`, label, ms);
const mode = (name, timeout) => until(`document.documentElement.dataset.mode === '${name}'`, name, timeout);
const apiState = () => fetch(`http://127.0.0.1:${port}/api/state?media=cd`).then(response => response.json());

async function capture(step, zh, en) {
  for (const [lang, check] of [['zh', zh], ['en', en]]) {
    if (await js('document.documentElement.dataset.lang') !== lang) await click('#lang');
    await check();
    if (!shots) continue;
    await js('document.fonts.ready');
    const {data} = await cdp('Page.captureScreenshot', {format:'png'});
    await writeFile(join(shots, `${step}-${lang}.png`), Buffer.from(data, 'base64'));
  }
  await click('#lang');
}

async function virtualBurn(path) {
  const result = await labCli('dp', '--lab', lab, '--', 'burn', '--drive', 'X:', '--iso', join(lab, path),
    '--media', 'cd', '--speed', '16', '--yes-write');
  transcript += result.stdout + result.stderr;
  const log = await readFile(join(lab, path + '.burn.jsonl'), 'utf8');
  const burn = log.trim().split(/\r?\n/).map(row => JSON.parse(row)).findLast(event => event.type === 'burn_result');
  assert.equal(burn.result, 'completed');
  assert.equal(burn.verification.ok, 96);
  for (const field of ['differing', 'unreadable', 'untested']) assert.equal(burn.verification[field], 0, field);
  return burn;
}

try {
  if (shots) await mkdir(shots, {recursive:true});
  if (netlog) await mkdir(netlog, {recursive:true});
  await labCli('box', '--lab', lab, '--media', 'cd-r', '--count', '2', '--seed', '180');
  const box = JSON.parse(await readFile(join(lab, 'box.json'), 'utf8'));
  await labCli('tray', '--lab', lab, '--disc', box.discs[0]);
  const labEnv = {...env, DISC_PROBE_NO_DRIVES:'0', DISCPROBE_DISCLAB:lab, DISCLAB_ROOT:root,
    DISCPROBE_HOME:lab, PYTHONPATH:[join(root, 'disclab/boot'), root].join(delimiter),
    ...(netlog ? {DISCPROBE_CONNECTION_LOG:join(netlog, 'connections.jsonl')} : {})};
  server = spawn(python, ['-X', 'utf8', '-B', join(root, 'tests/reshoot_lab_fixture.py'), 'serve', lab, '0'],
    {cwd:root, env:labEnv, windowsHide:true, stdio:['ignore','pipe','pipe']});
  for (const stream of [server.stdout, server.stderr]) stream.on('data', data => { transcript += data; });
  port = await waitFor(async () => JSON.parse(await readFile(join(lab,'ready.json'), 'utf8').catch(() => '{}')).port,
    'Disc Lab WebUI did not start');
  const netArgs = netlog ? [`--log-net-log=${join(netlog, 'chrome-net.json')}`, '--net-log-capture-mode=Default'] : [];
  browser = launchBrowser(chosen, join(base, 'profile'), ['--mute-audio', '--remote-debugging-port=0', ...netArgs, 'about:blank'],
    {disableGpu:true, stdio:'ignore'});
  const debugPort = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0],
    'Browser did not start');
  const pages = await fetch(`http://127.0.0.1:${debugPort}/json/list`).then(response => response.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data), reply = pending.get(message.id);
    if (!reply) return;
    pending.delete(message.id);
    clearTimeout(reply.timer);
    if (message.error) reply.reject(Error(JSON.stringify(message.error))); else reply.resolve(message.result);
  };
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', {width:1440, height:900, deviceScaleFactor:1, mobile:false});
  await cdp('Emulation.setEmulatedMedia', {features:[{name:'prefers-reduced-motion', value:'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    localStorage.setItem('dp-lang', 'zh');
    localStorage.setItem('dp-disc-kind', '["cd","-R"]');
    localStorage.setItem('dp-theme', 'light');
    window.cdErrors = [];
    addEventListener('error', e => { if (e.message) cdErrors.push(e.message); });
    addEventListener('unhandledrejection', e => cdErrors.push(String(e.reason)));
    if (${process.platform !== 'win32'}) {
      const fetchState = fetch.bind(window);
      window.fetch = async (path, options) => {
        const response = await fetchState(path, options);
        if (typeof path !== 'string' || !path.startsWith('/api/state') || !response.ok) return response;
        return Response.json({...await response.json(), platform:'win32'});
      };
    }`});
  await cdp('Page.navigate', {url:`http://127.0.0.1:${port}/home/`});
  await until(`document.documentElement?.dataset.navigation === 'ready' && !document.querySelector('#next')?.disabled`, 'home');
  await click('#next');
  await mode('newplan');
  await until(`document.querySelector('.np-cal-go') && !document.querySelector('.np-cal-go').hidden`, 'new CD batch can be measured');
  await click('.np-cal-go');
  await mode('cal');
  await nextIs('检测光盘');
  await click('#next');
  await nextIs('生成测量镜像');
  await click('#next');
  await until(`document.querySelector('pre.cal-cmd')?.textContent.includes('burn_imapi.ps1')`, 'measurement image and command', 120000);
  const random = (await apiState()).jobs.find(job => job.action === 'random');
  assert.equal(random.exit, 0, JSON.stringify(random));
  const measurementBurn = await virtualBurn(random.args.output);
  await click('#next');
  await until(`document.querySelector('#measurement-confirm')`, 'recorded measurement disc');
  await click('#measurement-confirm');
  await nextIs('测转速');
  await click('#next');
  await nextIs('保存测量', 240000);
  await click('#next');
  await capture('01-saved', async () => {
    await nextIs('刻标靶盘');
    assert.match(await text('#cal'), /另一张同批空白盘|换一张同批空白盘/);
    // Straight after measuring, as from the library: a target burned outside the core can be photographed.
    assert.equal(await text('#cal-cd-photo'), '标靶盘已刻好？去拍照');
  }, async () => {
    await nextIs('Burn the target disc');
    assert.match(await text('#cal'), /another blank from the same batch/);
    assert.equal(await text('#cal-cd-photo'), 'Already burned a target disc? Take photos');
  });

  await click('#next');
  await mode('burn', 180000);
  const {jobs, catalogue} = await apiState();
  const target = jobs.find(job => job.action === 'checkdisc');
  assert.equal(target.exit, 0, JSON.stringify(target));
  assert.equal(target.media, 'cd');
  assert.equal(target.args.geo, catalogue.cd[0].geo);
  await capture('02-burn', async () => {
    await nextIs('标靶盘已刻好，去拍照');
    assert.match(await text('.burn-result p'), /换一张同批空白盘/);
    assert.match(await text('.burn-path'), /burn_imapi\.ps1.*cd-target.*\.iso/);
  }, async () => {
    await nextIs('Target burned: take photos');
    assert.match(await text('.burn-result p'), /another blank from the same batch/);
  });
  await labCli('tray', '--lab', lab, '--disc', box.discs[1]);
  const targetBurn = await virtualBurn(target.args.output);
  const state = JSON.parse(await readFile(join(lab,'state.json'), 'utf8'));
  assert.ok(state.burns[box.discs[0]].sessions[0].iso.endsWith(random.args.output.split('/').at(-1)));
  assert.ok(state.burns[box.discs[1]].sessions[0].iso.endsWith(target.args.output.split('/').at(-1)));
  await nextIs('标靶盘已刻好，去拍照');
  await click('#next');
  await capture('03-photo', async () => {
    await until(`document.querySelector('.pc-paper')?.textContent.includes('拍照，读出沿轨常数')`, 'CD photo page');
    assert.match(await text('#cal'), /标靶盘号/);
  }, async () => {
    await until(`document.querySelector('.pc-paper')?.textContent.includes('Read the along-track constant from photos')`, 'English CD photo page');
    assert.match(await text('#cal'), /Target disc number/);
  });
  const [inner, outer] = catalogue.cd[0].measured_mm;
  await until(`document.querySelector('.pc-range text')`, 'photo page after returning to Chinese');
  // The measured ends are written once on their own line under the axis (walk 2 #18), not as axis ticks.
  const labels = await js(`Array.from(document.querySelectorAll('.pc-range text'), node => node.textContent)`);
  const measured = [Math.max(24, inner), Math.min(58, outer)].map(radius => Number(radius.toFixed(3)));
  assert.ok(labels.includes(`${measured[0]}–${measured[1]} mm`), JSON.stringify({measured, labels}));
  assert.deepEqual(await js('window.cdErrors'), []);
  console.log(JSON.stringify({measurement:measurementBurn.verification, target:targetBurn.verification,
    measurementDisc:box.discs[0], targetDisc:box.discs[1], targetImage:target.args.output}));
} catch (error) {
  transcript += '\n' + error.stack + '\n' + (error.stdout || '') + (error.stderr || '');
  throw error;
} finally {
  await stopBrowser(browser, socket);
  if (server?.exitCode === null && server.signalCode === null) {
    const exited = once(server, 'close');
    if (process.platform === 'win32') await exec('taskkill', ['/T','/F','/PID',String(server.pid)], {windowsHide:true});
    else server.kill();
    await exited;
  }
  if (shots) await writeFile(join(shots, 'cd-target-browser.log'), transcript);
  if (netlog) await writeFile(join(netlog, 'transcript.log'), transcript);
  removeProfile(base, tmpdir());
}
