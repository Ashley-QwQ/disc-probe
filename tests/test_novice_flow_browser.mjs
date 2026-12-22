// Real WebUI and Disc Lab; the measurement image is sparse and only the virtual drive writes.
import assert from 'node:assert/strict';
import {execFileSync, spawn, spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, realpath, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';

const chosen = selectBrowser();
assert.ok(chosen.shell, 'Use chrome-headless-shell');
const base = await mkdtemp(join(tmpdir(), 'novice-flow-'));
const lab = join(base, 'lab'), shots = process.env.NOVICE_FLOW_SHOTS;
if (shots) await mkdir(shots, {recursive: true});
const python = process.env.PYTHON ?? 'python';
const env = {...process.env, TEMP: base, TMP: base, PYTHONIOENCODING: 'utf-8'};
const pending = new Map(), checks = [];
let socket, seq = 0, browser, server, log = '', url;

function cdp(method, params = {}) {
  const id = ++seq;
  const result = new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
  socket.send(JSON.stringify({id, method, params}));
  return result;
}
async function evaluate(expression) {
  const r = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
  assert.ok(!r.exceptionDetails, r.exceptionDetails?.exception?.description);
  return r.result.value;
}
async function waitFor(probe, name, timeout = 45000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const result = await probe();
    if (result) return result;
    await delay(75);
  }
  throw Error(name);
}
const until = (expression, name, timeout) => waitFor(() => evaluate(expression).catch(() => false), name, timeout);
const sel = selector => `document.querySelector(${JSON.stringify(selector)})`;
const click = selector => evaluate(sel(selector) + '.click()');
const mode = name => until(`document.documentElement.dataset.mode === ${JSON.stringify(name)}`, name);
const text = selector => evaluate(sel(selector) + '?.textContent ?? ""');
const viewport = width => cdp('Emulation.setDeviceMetricsOverride', {width, height: 900, deviceScaleFactor: 1, mobile: false});
const advance = phase => writeFile(join(lab, phase + '.go'), '');
async function connect(page) {
  socket?.close();
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data), reply = pending.get(message.id);
    if (!reply) return;
    pending.delete(message.id);
    if (message.error) reply.reject(Error(JSON.stringify(message.error))); else reply.resolve(message.result);
  };
  await cdp('Page.enable');
  await viewport(1440);
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `
    localStorage.setItem('dp-lang', 'zh');
    localStorage.setItem('dp-disc-kind', '["dvd","-R"]');
    localStorage.setItem('dp-theme', 'light');
    window.flowErrors = [];
    addEventListener('error', e => flowErrors.push(e.message));
    addEventListener('unhandledrejection', e => flowErrors.push(String(e.reason)));`});
  await cdp('Page.navigate', {url});
}
async function capture(name, width = 1440) {
  await viewport(width);
  if (!shots) return;
  await evaluate('document.fonts.ready');
  await delay(250);
  const {data} = await cdp('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
  await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
}
async function check(name, probe) {
  try { await probe(); checks.push({name}); }
  catch (error) { checks.push({name, error: error.message}); }
}
async function state() {
  const page = new URL(url);
  return fetch(new URL('/api/state', page), {
    headers: {'X-Discprobe-Token': page.searchParams.get('token')},
  }).then(r => r.json());
}

try {
  server = spawn(python, ['-X', 'utf8', '-B', resolve('tests/novice_flow_lab_fixture.py'), lab],
    {windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], env});
  for (const stream of [server.stdout, server.stderr]) stream.on('data', data => log += data);
  url = await waitFor(() => {
    assert.equal(server.exitCode, null, log);
    return log.match(/http:\/\/127\.0\.0\.1:\d+\/home\/\?token=[\w-]+/)?.[0];
  }, 'Lab WebUI did not start');
  browser = launchBrowser(chosen, join(base, 'profile'), ['--mute-audio', '--disable-component-update', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu: true, windowsHide: true, stdio: 'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0],
    'Browser did not start');
  const cdpBase = `http://127.0.0.1:${port}/json`;
  const pages = await fetch(cdpBase + '/list').then(r => r.json());
  const original = pages.find(page => page.type === 'page');
  await connect(original);
  await until('document.documentElement.dataset.navigation === "ready" && !document.querySelector("#next")?.disabled', 'home');
  await click('#next');
  await mode('newplan');
  await until(`${sel('.np-cal-go')} && !${sel('.np-cal-go')}.hidden`, 'drive supplied a batch to calibrate');
  await evaluate(`(() => { const name = ${sel('.np-name')}; name.value = '我的测量作品';
    name.dispatchEvent(new Event('input', {bubbles: true})); })()`);
  await click('.np-cal-go');
  await mode('cal');
  await click('#next');
  await until(`${sel('#next-text')}?.textContent === '生成测量镜像'`, 'disc detected');
  await capture('01-disc-detected');
  await check('disc profile and sector units in Chinese', async () => {
    assert.equal(await text('#cal h2'), 'DVD-R');
    assert.match(await text('#cal .lede'), /扇区/);
    assert.match(await text('#cal .cal-drive-profile'), /DVD-R Sequential/);
  });

  await click('#next');
  await until(`${sel('#cal h2')}?.textContent === '正在生成测量镜像'`, 'generating image');
  await until(`${sel('.cal-stage')} && !${sel('.cal-stage')}.hidden`, 'calibration stage');
  await capture('02-generating');
  await check('generation shows a stage without a percentage', async () => {
    assert.equal(await evaluate(`${sel('.cs-big')}.hidden`), true);
    assert.match(await text('#next-why'), /关掉网页也会继续/);
    assert.doesNotMatch(await evaluate('document.title'), /%/);
  });
  await advance('generate');
  await until(`${sel('.kit-slide-knob')}?.getAttribute('aria-disabled') === 'false'`, 'measurement burn ready');
  await evaluate(`${sel('.kit-slide-knob')}.focus()`);
  const end = {key: 'End', code: 'End', windowsVirtualKeyCode: 35};
  await cdp('Input.dispatchKeyEvent', {...end, type: 'keyDown'});
  await delay(1250);
  await cdp('Input.dispatchKeyEvent', {...end, type: 'keyUp'});

  await until(`${sel('#cal h2')}?.textContent === '正在封盘'`, 'finalizing');
  await capture('03-finalizing');
  await check('finalization separates write progress from stage and hides unknown ETA', async () => {
    assert.match(await text('.cs-big'), /写入进度/);
    assert.match(await text('.cs-big b'), /100%/);
    assert.doesNotMatch(await text('#next-text') + await text('#job-time') + await text('.cs-big'), /0:00/);
  });
  await advance('finalize');
  await until(`${sel('#cal h2')}?.textContent === '正在抽查回读'`, 'sampled read-back');
  assert.deepEqual(await evaluate('window.flowErrors'), []);
  const otherTab = await fetch(cdpBase + '/new?about:blank', {method: 'PUT'}).then(r => r.json());
  assert.ok((await fetch(cdpBase + '/close/' + original.id)).ok);
  await connect(otherTab);
  await until(`document.documentElement.dataset.navigation === 'ready' && ${sel('#cal h2')}?.textContent === '正在抽查回读'`, 'read-back resumes in the new tab');
  await capture('04-reading-back');
  await check('read-back has its own visible stage and no write ETA', async () => {
    assert.match(await text('#job-name'), /抽查回读/);
    assert.doesNotMatch(await text('#next-text') + await text('#job-time') + await text('.cs-big'), /0:00/);
  });
  await advance('verify');
  await until(`${sel('#cal h2')}?.textContent === '测量结果'`, 'calibration result', 180000);
  const calibration = (await state()).jobs.find(job => job.action === 'calibrate');
  assert.equal(calibration.exit, 0, JSON.stringify(calibration));
  assert.equal(calibration.result.disc.closed, true);
  await capture('05-measured');
  await check('drive status uses the fresh post-burn report', async () => {
    assert.equal(await evaluate(`${sel('#drivebar')}.dataset.state`), 'recorded');
  });
  await click('#next');
  await until(`${sel('#cal h2')}?.textContent === '预设已保存'`, 'measurement saved');
  await capture('06-saved');
  await check('photo stays pending on the saved measurement', async () => {
    assert.equal(await evaluate(`${sel('#cal-ruler .step:last-child')}.dataset.s`), 'next');
    assert.match(await text('#cal-ruler .step:last-child'), /待拍/);
  });
  await check('continue restores the named work and its saved batch', async () => {
    assert.match(await text('#cal-continue-work'), /用刚标定的这批盘继续做图/);
    await click('#cal-continue-work');
    await mode('newplan');
    await until(`${sel('#np-batch')}?.value === ${JSON.stringify(calibration.result.disc.mid)}`, 'saved batch is preselected');
    assert.equal(await evaluate(`${sel('.np-name')}.value`), '我的测量作品');
    await until(`!${sel('.np-disc-help')}?.textContent.includes('正在读')`, 'drive status in the restored work');
    await capture('07-work-restored');
  });

  // Open the production burn component with the finished fixture image. The same API performs
  // the read-only checks as the work's burn page. No second burn is allowed in this scene.
  await evaluate(`(async () => {
    const backend = await import('./api.js'), burn = await import('./burn.js');
    const {checkBurn} = await import('./burn-preflight.js');
    if (document.documentElement.dataset.mode === 'newplan') (await import('./newplan.js')).suspendNavigation();
    else (await import('./calibrate.js')).suspendNavigation();
    const iso = await backend.request('/api/iso?path=' + encodeURIComponent(${JSON.stringify(calibration.args.iso)}));
    const drive = {id: 'X:', name: 'Disc Lab X:', speeds: []};
    const ctx = {media: 'dvd', drive, iso, item: {name: ${JSON.stringify(calibration.result.disc.mid)}},
      preflight: true, back() {}, burn() { throw Error('Unexpected second burn'); },
      async recheck() {
        const seen = await checkBurn(backend, {action: 'burn', drive: drive.id, media: 'dvd', args: {iso: iso.path}});
        ctx.burnGate = seen.gate;
        ctx.burnDisc = seen.disc;
        ctx.discIn = !!seen.disc?.present;
        drive.speeds = seen.speeds_x ?? [];
      }
    };
    const meta = await fetch('rows.json').then(r => r.json());   // the scene's scale, as the home page passes it
    burn.start({backend, meta, cam: document.querySelector('.cam'), burnerLayer: document.querySelector('.layer.burner'),
      reduce: true, $: id => document.getElementById(id),
      lang: () => document.documentElement.lang === 'en' ? 'en' : 'zh',
      setTray() {}, placeDisc() {},
      nextWhy: words => { document.getElementById('next-why').textContent = document.getElementById('next').disabled ? words : ''; }
    }, ctx);
  })()`);
  await mode('burn');
  await until(`${sel('.burn-medium p')}.textContent.includes('已封盘')`, 'finalized disc spotted');
  await capture('08-finalized-disc');
  await capture('08-finalized-disc-390', 390);
  await check('finalized disc gives the same next step at the top and bottom', async () => {
    assert.match(await text('.burn-medium p'), /换一张这批的空白盘/);
    assert.match(await text('#next-why'), /换一张这批的空白盘/);
    assert.doesNotMatch(await text('.burn-medium p'), /Sequential/);
    assert.match(await text('.burn-medium details'), /DVD-R Sequential/);
    assert.equal(await evaluate(`${sel('#next')}.disabled`), true);
  });
  await evaluate(`document.documentElement.lang = 'en'; dispatchEvent(new Event('dp-lang'))`);
  await capture('08-finalized-disc-en');
  await check('English finalized-disc guidance uses the familiar disc name', async () => {
    assert.match(await text('.burn-medium p'), /DVD-R is finalized.*blank from this batch/);
    assert.doesNotMatch(await text('.burn-medium p'), /Sequential/);
  });
  await evaluate(`document.documentElement.lang = 'zh'; dispatchEvent(new Event('dp-lang'))`);
  // The page watches the tray with the core's read-only swap job (TEST UNIT READY only). Swap the disc
  // once that job is looking, as a person would: one opened after the change never sees it change.
  await check('a sealed disc starts the read-only tray watch, not repeated disc checks', () => waitFor(async () => {
    const page = new URL(url), watch = (await state()).jobs.find(j => j.action === 'swap' && j.exit == null);
    if (!watch) return false;
    const {events} = await fetch(new URL(`/api/jobs/${watch.id}`, page),
      {headers: {'X-Discprobe-Token': page.searchParams.get('token')}}).then(r => r.json());
    return events.some(e => e.type === 'tray');
  }, 'swap job never watched the tray', 15000));
  const visibility = hidden => evaluate(`Object.defineProperty(document, 'hidden', {configurable: true, get: () => ${hidden}});
    document.dispatchEvent(new Event('visibilitychange'))`);
  await visibility(true);
  await check('a hidden tab lets go of the drive', () => waitFor(async () =>
    !(await state()).jobs.some(j => j.action === 'swap' && j.exit == null), 'swap job kept the drive while hidden', 8000));
  await visibility(false);
  await check('shown again, the page looks once and watches the tray again', () => waitFor(async () => {
    const page = new URL(url), watch = (await state()).jobs.find(j => j.action === 'swap' && j.exit == null);
    if (!watch) return false;
    const {events} = await fetch(new URL(`/api/jobs/${watch.id}`, page),
      {headers: {'X-Discprobe-Token': page.searchParams.get('token')}}).then(r => r.json());
    return events.some(e => e.type === 'tray');
  }, 'no new tray watch', 15000));
  // walk 3: "check again" while the tray watch holds the drive answered 409 drive_busy; it now waits for the watch
  await click('.burn-actions [data-a="recheck"]');
  await check('a check by hand while the tray is watched does not find the drive busy', async () => {
    await until(`!${sel('.burn-medium p')}.textContent.includes('正在检查') && ${sel('.burn-medium p')}.textContent.includes('已封盘')`, 'check by hand finished', 15000);
    assert.doesNotMatch(await text('.burn-medium p') + await text('.burn-result p'), /另一个窗口或命令|drive_busy/);
  });
  await check('after the check by hand the tray is watched again', () => waitFor(async () => {
    const page = new URL(url), watch = (await state()).jobs.find(j => j.action === 'swap' && j.exit == null);
    if (!watch) return false;
    const {events} = await fetch(new URL(`/api/jobs/${watch.id}`, page),
      {headers: {'X-Discprobe-Token': page.searchParams.get('token')}}).then(r => r.json());
    return events.some(e => e.type === 'tray');
  }, 'no tray watch after the check by hand', 15000));
  execFileSync(python, ['-X', 'utf8', '-B', '-m', 'disclab', 'swap', '--lab', lab], {env, windowsHide: true});
  const ready = `${sel('.burn-consent')}.getBoundingClientRect().height > 0`;
  await check('physical swap in Lab triggers another preflight automatically', () => until(ready, 'blank did not become ready', 8000));
  await check('the tray watch ends once a blank is in', () => waitFor(async () =>
    !(await state()).jobs.some(j => j.action === 'swap' && j.exit == null), 'swap job still running', 5000));
  if (!await evaluate(ready)) {
    await click('.burn-actions [data-a="recheck"]');
    await until(ready, 'manual check after swap');
  }
  await capture('09-confirmation-390', 390);
  await check('390px footer directs the user to scroll to the checkbox', async () => {
    // The page repaints the hint on resize, which the browser dispatches after the viewport override returns.
    await until(`/向下滚动.*勾选/.test(${sel('#next-why')}.textContent)`, 'scroll hint at 390px');
    assert.equal(await evaluate(`${sel('.burn-consent')}.getBoundingClientRect().bottom > ${sel('.burn-page')}.getBoundingClientRect().bottom`), true);
    assert.match(await text('#next-why'), /向下滚动.*勾选/);
    assert.equal(await evaluate(`${sel('#next')}.disabled`), true);
    await evaluate(`${sel('.burn-consent')}.scrollIntoView({block: 'center'})`);
    await until(`${sel('#next-why')}.textContent === '勾选确认后再滑动'`, 'confirmation hint after scrolling');
  });
  await evaluate(`${sel('.burn-page')}.scrollTop = 0; window.scrollTo(0, 0)`);
  await check('small windows show the speed and the checkbox without scrolling', async () => {
    for (const [width, height] of [[800, 600], [1024, 768], [1280, 720], [1440, 900]]) {
      await cdp('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false});
      await until(`innerWidth === ${width} && innerHeight === ${height}`, 'viewport');
      const seen = await evaluate(`(() => {
        const page = ${sel('.burn-page')}, view = page.getBoundingClientRect();
        const rect = s => page.querySelector(s).getBoundingClientRect();
        const box = rect('.burn-consent'), speed = rect('.burn-speed select');
        return {top: page.scrollTop, boxIn: box.top >= view.top && box.bottom <= view.bottom + 1,
          speedIn: speed.height > 0 && speed.top >= view.top && speed.bottom <= box.top + 1};
      })()`);
      assert.deepEqual(seen, {top: 0, boxIn: true, speedIn: true}, `${width}x${height}`);
    }
    await viewport(390);
  });
  await evaluate(`document.documentElement.lang = 'en'; dispatchEvent(new Event('dp-lang'))`);
  await capture('10-confirmation-en-390', 390);
  await check('narrow confirmation guidance is also in English', async () => {
    assert.match(await text('#next-why'), /Scroll down.*tick/i);
  });
  assert.deepEqual(await evaluate('window.flowErrors'), []);
  assert.deepEqual((await state()).jobs.filter(job => job.action === 'burn'), []);
  if (shots) await writeFile(join(shots, 'assertions.json'), JSON.stringify(checks, null, 2));
  for (const {name, error} of checks) console.log(`${error ? 'FAIL' : 'PASS'} ${name}${error ? ': ' + error : ''}`);
  assert.equal(checks.filter(c => c.error).length, 0);
} catch (error) {
  if (shots) {
    await writeFile(join(shots, 'server.log'), log);
    if (url) await writeFile(join(shots, 'state.json'), JSON.stringify(await state().catch(() => null), null, 2));
    if (socket?.readyState === WebSocket.OPEN) {
      await writeFile(join(shots, 'page.txt'), await evaluate('document.body.innerText').catch(() => ''));
      await capture('failure').catch(() => {});
    }
  }
  throw error;
} finally {
  if (server && server.exitCode === null) {
    const closed = once(server, 'exit');
    if (process.platform === 'win32') spawnSync('taskkill', ['/T', '/F', '/PID', String(server.pid)], {windowsHide: true});
    else server.kill();
    await closed;
  }
  try { await stopBrowser(browser, socket); }
  finally {
    const folder = await realpath(base), parent = await realpath(tmpdir());
    assert.equal(dirname(folder), parent);
    await rm(folder, {recursive: true, force: true, maxRetries: 8, retryDelay: 300});
  }
}
