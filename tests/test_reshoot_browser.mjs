// The shipped desktop workflow against Disc Lab, with the real reader and sampler.
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {copyFileSync, createReadStream, existsSync, linkSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {delimiter, isAbsolute, join, relative, resolve} from 'node:path';

const root = resolve(import.meta.dirname, '..');
const base = resolve(process.env.RESHOOT_TEST_ROOT ?? join(tmpdir(), 'discprobe-reshoot'));
const shots = resolve(process.env.RESHOOT_SHOTS ?? join(base, 'shots'));
mkdirSync(base, {recursive:true}); mkdirSync(shots, {recursive:true});
const browserBin = selectBrowser({legacy: ['PASTWORKS_TEST_BROWSER']});
const python = process.env.PYTHON ?? 'python';
const fixture = join(root, 'tests/reshoot_lab_fixture.py');
const profile = mkdtempSync(join(base, 'profile-'));
const cache = mkdtempSync(join(base, 'check-iso-'));
const delay = ms => new Promise(done => setTimeout(done, ms));
const proof = [];
const env = {...process.env, DISCPROBE_WORKERS:'2', OPENBLAS_NUM_THREADS:'1',
  OPENCV_FOR_THREADS_NUM:'2', PYTHONHASHSEED:'0', PYTHONDONTWRITEBYTECODE:'1'};
let browser, server, socket, seq = 0, origin, port;
const pending = new Map();

async function removeTemp(path) {
  if (!existsSync(path)) return;
  const entry = relative(realpathSync(base), realpathSync(path));
  assert.ok(entry && !entry.startsWith('..') && !isAbsolute(entry), path);
  try { rmSync(path, {recursive:true, force:true, maxRetries:4, retryDelay:250}); }
  catch (error) {
    if (process.platform !== 'win32' || error.code !== 'EPERM') throw error;
    await command(path, 'clean', base);
  }
}
function processFor(lab, task, ...args) {
  const params = [fixture, task, lab, ...args.map(String)];
  const activeEnv = task === 'serve' ? {...env, DISCPROBE_DISCLAB:lab, DISCLAB_ROOT:root, DISC_PROBE_NO_DRIVES:'0',
    PYTHONPATH:[join(root, 'disclab/boot'), root, env.PYTHONPATH].filter(Boolean).join(delimiter),
    DISCPROBE_HOME:lab, DISCPROBE_PLAIN:'1', PYTHONIOENCODING:'utf-8'} : env;
  const child = spawn(python, ['-X', 'utf8', '-B', ...params], {cwd:root, env:activeEnv, windowsHide:true, stdio:['ignore','pipe','pipe']});
  let log = '';
  child.stdout.on('data', b => { log += b; });
  child.stderr.on('data', b => { log += b; });
  const done = new Promise((done, reject) => {
    child.once('error', reject);
    child.once('close', code => done({code, log}));
  });
  return {child, done, output:() => log};
}
async function command(lab, task, ...args) {
  const {code, log} = await processFor(lab, task, ...args).done;
  assert.equal(code, 0, log);
  process.stdout.write(log);
  return log;
}
async function waitFor(fn, message, timeout = 60000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const value = await fn();
    if (value) return value;
    await delay(100);
  }
  throw Error(message);
}
function cdp(method, params = {}) {
  const id = ++seq;
  return new Promise((done, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error('CDP timeout: ' + method)); }, 15000);
    pending.set(id, {done, reject, timer});
    socket.send(JSON.stringify({id,method,params}));
  });
}
async function js(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise:true, returnByValue:true});
  assert.ok(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
async function pageHas(expression, message, timeout) {
  try { await waitFor(() => js(expression), message, timeout); }
  catch (error) {
    throw Error(error.message + ': ' + JSON.stringify(await js('({mode:document.documentElement?.dataset.mode,errors:window.reshootErrors,text:document.body?.innerText.slice(-3000)})')));
  }
}
async function size(width) {
  await cdp('Emulation.setDeviceMetricsOverride', {width, height:width === 390 ? 844 : 900, deviceScaleFactor:1, mobile:false});
}
async function capture() {
  for (const lang of ['zh','en']) {
    await js(`if (document.documentElement.dataset.lang !== '${lang}') document.getElementById('lang').click()`);
    for (const theme of ['paper','dark']) {
      await js(`document.documentElement.dataset.theme='${theme}'`);
      for (const width of [1440,390]) {
        await size(width);
        await js('document.fonts.ready'); await delay(150);
        assert.ok(await js('document.querySelector("#photo-burns").getBoundingClientRect().right <= innerWidth + 1'));
        const result = await cdp('Page.captureScreenshot', {format:'png', captureBeyondViewport:false});
        writeFileSync(join(shots, `reshoot-${theme}-${lang}-${width}.png`), Buffer.from(result.data, 'base64'));
      }
    }
  }
  await size(1440);
}
async function start(lab, preferred = 0) {
  const ready = join(lab, 'ready.json');
  rmSync(ready, {force:true});
  server = processFor(lab, 'serve', preferred);
  const record = await waitFor(() => {
    try { return JSON.parse(readFileSync(ready, 'utf8')); } catch { return null; }
  }, 'webui did not start');
  port = record.port; origin = `http://127.0.0.1:${port}`;
}
async function stop() {
  if (!server) return;
  if (process.platform === 'win32' && server.child.exitCode === null && server.child.signalCode === null) {
    await new Promise(resolve => {
      const taskkill = spawn('taskkill', ['/T', '/F', '/PID', String(server.child.pid)], {windowsHide:true, stdio:'ignore'});
      taskkill.once('error', resolve);
      taskkill.once('close', resolve);
    });
  }
  if (server.child.exitCode === null && server.child.signalCode === null) server.child.kill();
  await server.done;
  server = null;
}
async function api(path, payload) {
  const reply = await fetch(origin + path, payload === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload),
  });
  const out = await reply.json();
  if (!reply.ok) throw Object.assign(Error(JSON.stringify(out)), {status:reply.status, code:out.code});
  return out;
}
async function job(payload, timeout = 240000) {
  const {job:id} = await api('/api/run', payload);
  const final = await waitFor(async () => {
    const snapshot = await api('/api/jobs/' + id);
    return snapshot.exit === null ? null : snapshot;
  }, `job did not finish: ${payload.action}`, timeout);
  assert.equal(final.exit, 0, JSON.stringify(final.events.slice(-8)));
  return final;
}
async function burn(iso) {
  const request = {action:'burn', drive:'X:', media:'dvd', args:{iso, speed:8}};
  const {token} = await waitFor(async () => {
    try {
      const checked = await api('/api/burn-check', request);
      assert.equal(checked.gate, null, JSON.stringify(checked));
      return await api('/api/burn-token', request);
    }
    catch (error) { if (error.code === 'drive_busy') return null; throw error; }
  }, 'virtual drive remained busy');
  const result = await job({...request, burn_token:token});
  const event = result.events.find(e => e.type === 'burn_result');
  assert.equal(event?.result, 'completed');
  assert.equal(event?.verification?.differing, 0);
  assert.match(event.disc_id, /^C\d{4}-\d{4}$/);
  assert.match(event.burn_record, /^[a-f0-9]{64}$/);
  return event;
}
async function hash(path) {
  const digest = createHash('sha256');
  for await (const chunk of createReadStream(path)) digest.update(chunk);
  return digest.digest('hex');
}
async function library() {
  await cdp('Page.navigate', {url:origin + '/home/#/library'});
  await pageHas('document.documentElement?.dataset.navigation === "ready" && document.getElementById("library-check-photo")?.hidden === false', 'library entry visible');
}
async function enter() { await js('document.getElementById("library-check-photo").click()'); }
async function reload() {
  await delay(300); // allow the existing navigation snapshot to commit to IndexedDB
  await cdp('Page.reload');
  await pageHas('document.documentElement?.dataset.navigation === "ready" && !!document.querySelector("#photo-burn-confirmed")', 'selected burn restored');
}

async function holdBurn(label) {
  const slider = '.next-confirm [role="slider"]';
  await pageHas(`document.querySelector('${slider}')?.getAttribute('aria-disabled') === 'false'`, label);
  await js(`document.querySelector('${slider}').focus()`);
  await cdp('Input.dispatchKeyEvent', {type:'keyDown', key:' ', code:'Space'});
  await delay(1200);
  await cdp('Input.dispatchKeyEvent', {type:'keyUp', key:' ', code:'Space'});
}

async function blankCapacityScenario(reopen) {
  const lab = mkdtempSync(join(base, 'lab-capacity-'));
  const logName = join(base, `capacity-${reopen ? 'reopen' : 'same-page'}.log`);
  let transcript = '';
  try {
    await command(lab, 'prepare-blanks');
    await start(lab);
    assert.deepEqual((await api('/api/state')).drives.map(drive => drive.id), ['X:']);
    await cdp('Page.navigate', {url:origin + '/home/#/library'});
    await pageHas('document.documentElement?.dataset.navigation === "ready" && document.documentElement.dataset.home === "library"', 'library ready');
    await js('document.getElementById("library-calibrate").click()');
    await pageHas('document.documentElement.dataset.mode === "cal" && !document.getElementById("next").disabled', 'calibration is ready to inspect');
    await js('document.getElementById("next").click()');
    await pageHas('!!document.querySelector("#real-name") && !document.getElementById("next").disabled', 'blank batch detected');
    await js('document.getElementById("next").click()');
    await holdBurn('measurement disc is ready to burn');
    const calibration = await waitFor(async () => (await api('/api/state')).jobs.find(job => job.action === 'calibrate' && job.exit !== null),
      'measurement did not finish', 240000);
    assert.equal(calibration.exit, 0, JSON.stringify(calibration.result));
    const {geo, sectors, disc} = calibration.result;
    assert.ok(sectors > disc.sectors, 'blank capacity differs from the recorded measurement length');
    const record = JSON.parse(readFileSync(join(lab, geo.path, 'calibration.json'), 'utf8'));
    const batch = (await api('/api/catalogue')).dvd.find(row => row.geo === geo.path);
    assert.equal(record.sectors, sectors);
    assert.equal(batch.capacity_sectors, sectors);
    transcript += `Run ${geo.path}: blank ${sectors}, recorded ${disc.sectors}, ${record.capacity_source}\n`;
    await pageHas('!!document.querySelector("#left-input") && !document.getElementById("next").disabled', 'measurement result is ready');
    await js('document.getElementById("next").click()');
    await pageHas('!!document.querySelector("#cal-want-check")', 'measurement saved');
    await js('document.querySelector("#cal-want-check").click()');
    await pageHas('!!document.querySelector("#cal-check-later")', 'check disc offered');
    // The random image is no longer needed. Keep only the check-disc image in the Lab.
    rmSync(join(lab, calibration.args.iso));
    await command(lab, 'tray', 1);
    await js('document.getElementById("next").click()');
    const checkReady = await waitFor(() => js(`document.documentElement.dataset.mode === 'burn' ? 'ready' :
      document.querySelector('#cal .note[data-s="error"]')?.textContent`), 'check disc was not generated', 480000);
    assert.equal(checkReady, 'ready', checkReady);
    await pageHas('!document.querySelector(".burn-consent input")?.disabled && !document.querySelector(".burn-consent").hidden', 'blank check disc passed preflight');
    await js('document.querySelector(".burn-consent input").click()');
    await holdBurn('check disc is ready to burn');
    await pageHas('!document.getElementById("next").hidden && !document.getElementById("next").disabled', 'check disc burned', 120000);
    await js('document.getElementById("next").click()');
    await pageHas('!!document.querySelector(".pc-file")', 'photo page after the check-disc burn');
    const discNumber = 'document.querySelector(".pc-disc-id input[type=text]")?.value';
    const discId = await js(discNumber);
    assert.match(discId, /^C\d{4}-\d{4}$/);
    if (reopen) {
      const started = await js('performance.timeOrigin');
      await delay(300); // let the photo navigation snapshot commit
      await cdp('Page.reload');
      await pageHas(`performance.timeOrigin > ${started} && document.documentElement?.dataset.navigation === "ready" && !!document.querySelector(".pc-file")`, 'photo page restored after reload');
    }
    await pageHas('!!document.querySelector(".pc-file")', 'photo page is ready');
    transcript += await command(lab, 'shoot', 1, 1);
    const files = JSON.parse(readFileSync(join(lab, 'camera.json'), 'utf8'));
    const {root:document} = await cdp('DOM.getDocument');
    const {nodeId} = await cdp('DOM.querySelector', {nodeId:document.nodeId, selector:'.pc-file'});
    assert.ok(nodeId);
    await cdp('DOM.setFileInputFiles', {nodeId, files});
    await pageHas('!document.getElementById("next").disabled && /采用结果|Use the result/.test(document.getElementById("next-text").textContent)', 'photos agree and can be adopted', 240000);
    const photo = JSON.parse(readFileSync(join(lab, geo.path, 'photo.json'), 'utf8'));
    assert.equal(photo.verdict, 'ok');
    transcript += 'Agreeing photos: ' + photo.photos.filter(p => p.status === 'ok').length + '\n';
    await js('document.getElementById("next").click()');
    await pageHas('!!document.querySelector(".pc-disc-id input[type=number]") || /预设已保存|Preset saved/.test(document.querySelector("#cal h2")?.textContent)', 'photo adoption finished', 120000);
    assert.equal(await js('!!document.querySelector(".pc-disc-id input[type=number]")'), false, 'adoption asked for the blank capacity');
    const exports = (await api('/api/state')).jobs.filter(job => job.action === 'disexport');
    assert.equal(exports.at(-1)?.args.sectors, sectors, 'the export uses the measured blank capacity');
    assert.equal(exports.at(-1)?.exit, 0);
    const shift = exports.at(-1).result.photo_shift;
    // An accepted DVD photo offset goes into the preset's inner radius, in mm (CD presets carry channel frames).
    assert.equal(shift.written, true, JSON.stringify(shift));
    assert.ok(Number.isFinite(photo.offset_mm) && Math.abs(shift.L_mm - photo.offset_mm) < 1e-9, `${shift.L_mm} / ${photo.offset_mm}`);
    assert.equal('frames' in shift, false);
    const preset = JSON.parse(readFileSync(join(lab, exports.at(-1).result.path), 'utf8'));
    assert.equal(preset.preset.totalSectors, sectors);
    assert.equal(photo.disc_id, discId, 'the photographs keep the check-disc number');
    assert.deepEqual(await js('window.reshootErrors'), []);
    transcript += `Saved with ${sectors} sectors. Photo offset in the preset: ${shift.L_mm} mm.\n`;
    console.log(`Blank capacity ${reopen ? 'after reload' : 'on the same page'}: saved ${sectors} sectors after accepting the photos.`);
  } catch (error) {
    transcript += '\n' + error.stack + '\n' + (server?.output() || '');
    throw error;
  } finally {
    await cdp('Page.navigate', {url:'about:blank'}).catch(() => {});
    await stop();
    writeFileSync(logName, transcript);
    await removeTemp(lab);
  }
}

async function scenario(burnCount) {
  const prepared = burnCount === 1 && process.env.RESHOOT_PREPARED_LAB;
  const lab = prepared ? realpathSync(prepared) : mkdtempSync(join(base, `lab-${burnCount}-`));
  const entry = relative(realpathSync(base), realpathSync(lab));
  assert.ok(entry && !entry.startsWith('..') && !isAbsolute(entry), lab);
  const logName = join(base, `reshoot-${burnCount}.log`);
  let transcript = '';
  try {
    transcript += prepared ? 'Check ISO SHA-256: ' + await hash(join(lab, 'iso/check.iso')) + '\n'
      : await command(lab, 'prepare', ...(burnCount === 2 ? [cache] : []));
    const {run, iso} = JSON.parse(readFileSync(join(lab, 'fixture.json'), 'utf8'));
    await start(lab);
    if (burnCount === 1) {
      await library(); await enter();
      await pageHas('!!document.querySelector("#photo-burn-again") && document.getElementById("next").disabled', 'no completed burn gives a Burn button');
      await cdp('Page.navigate', {url:'about:blank'});
    }
    const events = [];
    for (let i = 0; i < burnCount; i++) {
      if (i) await command(lab, 'tray', i);
      events.push(await burn(iso));
    }
    const before = /Check ISO SHA-256: (\w+)/.exec(transcript)[1];
    assert.equal(await hash(join(lab, iso)), before);
    if (burnCount === 1) {
      linkSync(join(lab, iso), join(cache, 'check.iso'));
      copyFileSync(join(lab, 'iso/check.image.json'), join(cache, 'check.image.json'));
      copyFileSync(join(lab, 'iso/check.iso.verification.json'), join(cache, 'check.iso.verification.json'));
      copyFileSync(join(lab, 'check-arrow.png'), join(cache, 'check-arrow.png'));
    }
    await cdp('Page.navigate', {url:'about:blank'});
    const previousPort = port;
    await stop(); await start(lab, previousPort);
    const rows = (await api('/api/photo-burns?run=' + run)).burns;
    assert.deepEqual(rows.map(r => r.id), events.toReversed().map(e => e.burn_record));
    assert.equal(rows[0].path, 'Disc Lab');
    await library(); await enter();
    if (burnCount === 1) {
      await pageHas(`document.querySelector("#photo-burn-number")?.value === ${JSON.stringify(rows[0].disc_id)}`, 'single burn and its number selected');
    } else {
      await pageHas('document.querySelectorAll("#photo-burns input").length === 2', 'two completed burns listed');
      await capture();
      const ids = await js('Array.from(document.querySelectorAll("#photo-burns input")).map(o => o.value)');
      assert.deepEqual(ids, [rows[0].id, rows[1].id]);
      await js(`document.querySelector('#photo-burns input[value="' + CSS.escape(${JSON.stringify(rows[0].id)}) + '"]').click();`);
      await js(`const n = document.querySelector("#photo-burn-number"); n.value="marked-second"; n.dispatchEvent(new Event("input",{bubbles:true}));`);
    }
    const discId = burnCount === 1 ? rows[0].disc_id : 'marked-second';
    await js('document.getElementById("next").click()');
    await pageHas('!!document.querySelector("#photo-burn-confirmed")', 'photo page shows the confirmed burn');
    if (burnCount === 2) {
      await delay(300);
      await stop(); await start(lab, previousPort);
    }
    await reload();
    await pageHas(`document.querySelector(".pc-disc-id input")?.value === ${JSON.stringify(discId)}`, 'edited number survives refresh');
    transcript += await command(lab, 'shoot', burnCount - 1);
    const files = JSON.parse(readFileSync(join(lab, 'camera.json'), 'utf8'));
    const {root:document} = await cdp('DOM.getDocument');
    const {nodeId} = await cdp('DOM.querySelector', {nodeId:document.nodeId, selector:'.pc-file'});
    assert.ok(nodeId);
    await cdp('DOM.setFileInputFiles', {nodeId, files});
    const photoPath = join(lab, 'results', run, 'photo.json');
    const photo = await waitFor(() => {
      try { return JSON.parse(readFileSync(photoPath, 'utf8')); } catch { return null; }
    }, 'photo job did not write a result', 240000);
    const reading = photo.photos.map(p => [p.status, p.L_mm, p.c_deg]);
    transcript += 'Simulated photo readings: ' + JSON.stringify(reading) + '\n';
    assert.equal(photo.verdict, 'ok', JSON.stringify(reading));
    assert.equal(photo.burn_record.id, rows[0].id);
    const output = 'iso/picture.iso';
    const final = await job({action:'image', media:'dvd', args:{
      geo:'results/' + run, picture:'picture.png', output, diameter_mm:56, r_max:28,
    }});
    assert.ok(!JSON.stringify(final.events).includes('Photo L not applied'));
    assert.ok(JSON.stringify(final.events).includes('Photo L used:'));
    const {photo_l:decision} = JSON.parse(readFileSync(join(lab, 'iso/picture.image.json'), 'utf8'));
    assert.ok(decision.written, JSON.stringify(decision));
    const p = decision.provenance;
    assert.equal(p.disc_id, discId);
    assert.deepEqual(p.burn_path, {burner:rows[0].burner, path:rows[0].path, mode:rows[0].mode});
    assert.equal(p.burn_record.id, rows[0].id);
    assert.equal(p.burn_record.time, rows[0].time);
    assert.equal(p.burn_record.disc_id_overridden, burnCount === 2);
    proof.push({burnCount, photos:reading, L_mm:decision.L_mm, photo_l:p, checkISO:before, pictureISO:await hash(join(lab, output))});
    assert.deepEqual(await js('window.reshootErrors'), []);
    if (burnCount === 1) writeFileSync(join(shots, 'check-disc-arrow.png'), readFileSync(join(lab, 'check-arrow.png')));
  } catch (error) {
    transcript += '\n' + error.stack + '\n' + (server?.output() || '');
    throw error;
  } finally {
    await cdp('Page.navigate', {url:'about:blank'}).catch(() => {});
    await stop();
    writeFileSync(logName, transcript);
    await removeTemp(lab);
  }
}

try {
  browser = launchBrowser(browserBin, profile, ['--mute-audio', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu: true, windowsHide:true, stdio:'ignore'});
  const debugPort = await waitFor(() => {
    try { return readFileSync(devToolsPortFile(browser), 'utf8').split(/\r?\n/)[0]; } catch { return null; }
  }, 'headless test browser did not start');
  const targets = await fetch(`http://127.0.0.1:${debugPort}/json/list`).then(r => r.json());
  socket = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((done,reject) => { socket.onopen = done; socket.onerror = reject; });
  socket.onmessage = ({data}) => {
    const msg = JSON.parse(data), request = pending.get(msg.id);
    if (!request) return;
    pending.delete(msg.id);
    clearTimeout(request.timer);
    if (msg.error) request.reject(Error(JSON.stringify(msg.error))); else request.done(msg.result);
  };
  await cdp('Page.enable'); await size(1440);
  await cdp('Emulation.setEmulatedMedia', {features:[{name:'prefers-reduced-motion', value:'reduce'}]});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    window.reshootErrors=[];
    addEventListener('error', e => { if (e.message) reshootErrors.push(e.message); });
    addEventListener('unhandledrejection', e => reshootErrors.push(String(e.reason)));
    const request = window.fetch.bind(window);
    window.fetch = async (path, options) => {
      try { return await request(path, options); }
      catch (error) {
        // A busy Lab can drop a polling connection. Retrying a read cannot start another job.
        if (options?.method !== 'GET' || typeof path !== 'string' ||
            !(path.startsWith('/api/jobs/') || path.startsWith('/api/iso?'))) throw error;
        await new Promise(resolve => setTimeout(resolve, 250));
        return request(path, options);
      }
    };
  `});
  const capacityOnly = process.argv.includes('--capacity');
  if (!capacityOnly) {
    for (const count of [1,2]) await scenario(count);
    console.log('reshoot: 2 Disc Lab scenarios, 8 UI screenshots, 1 alignment-arrow preview');
  }
  if (!process.argv.includes('--reshoot-only')) {
    const modes = process.argv.includes('--same-page') ? [false] : process.argv.includes('--reopen') ? [true] : [false,true];
    for (const reopen of modes) await blankCapacityScenario(reopen);
  }
} finally {
  await stop();
  await stopBrowser(browser, socket);

  await removeTemp(profile);
  await removeTemp(cache);
  if (proof.length) writeFileSync(join(base, 'reshoot-evidence.json'), JSON.stringify(proof, null, 2));
}
