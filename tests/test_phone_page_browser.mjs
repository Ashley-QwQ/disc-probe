import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';

// A compact cached DVD map feeds the same Disc Lab renderer as the reshoot test.
// The desktop gets genuine burn metadata in the fixture's workspace, with no ISO.
const fixture = String.raw`
import json
from pathlib import Path
import sys
import threading
from unittest.mock import patch

import numpy as np
from disclab import burnmap, photos
from disclab.box import make_box
from disclab.lab import Lab, atomic_json
from discprobe import checkdisc, guide, news, photo, webui

root = Path(sys.argv[1])
lab = Lab(root)
make_box(lab, 'dvd-r', 1, seed=178)
disc = lab.box()['discs'][0]
answers = lab.answers()
truth = answers['discs'][disc]
truth.update(ecc_um=0, dish_mm=0, saddle_mm=0, varpitch_deg=[0] * len(truth['varpitch_deg']))
atomic_json(lab.answers_path, answers)
r, a = burnmap.grid()
labels = checkdisc.build_design()
x = np.clip(((r[:, None] * np.cos(a) + 60) / .02).astype(int), 0, 5999)
y = np.clip(((60 - r[:, None] * np.sin(a)) / .02).astype(int), 0, 5999)
codes = np.array([*range(258, 267), burnmap.MIXED], dtype=np.uint16)
pattern = np.where(r[:, None] > 58.2, burnmap.BLANK, codes[labels[y, x]])
map_path = burnmap.map_path(lab, disc)
map_path.parent.mkdir(parents=True)
np.savez_compressed(map_path, map=pattern, r0=burnmap.R0, dr=burnmap.DR, da_deg=burnmap.DA_DEG,
                    texture_codes=codes, texture_specs=checkdisc.TEXTURES)
files = photos.shoot(lab, disc, 3, root / 'camera', seed=173, style='flash',
    fixed=lambda i, _: dict(width=1600, height=1200, dist_mm=215, tilt_deg=20, az_deg=i*60,
        roll_deg=i*27, f35_mm=26, blur_px=.5, motion_px=0, noise=.5, veil=.04,
        shift_frac=0, fingers=0, k1=0, refraction=False))

def prepare(i):
    run = root / 'results' / f'geo-X-20261123-16000{i}'
    run.mkdir(parents=True)
    summary = run / 'summary.json'
    fit = dict(media='dvd', u=truth['u'], v=truth['v'], bit_nm_assumed=truth['b_nm'],
               measured_span_mm=[24, 58.2], angle_sigma_measured_span_deg=.03, chi2_per_dof=1,
               coverage=dict(measured_intervals_mm=[[24, 58.2]]))
    mid = ('RITEKF1', 'MCC 03RG20')[i]
    atomic_json(summary, dict(fit=fit, identity=dict(disc=mid, device_id='X:', drive='Disc Lab'),
                             setup=dict(last_lba=truth['capacity'] - 1), args=dict(drive='X:', media='dvd')))
    (run / 'targets.csv').write_text('lba,residual_deg,sigma_deg\n' + ''.join(
        f'{10000 + j * 50000},0.01,0.03\n' for j in range(guide.MIN_RUNGS)), encoding='utf-8')
    iso = root / 'iso' / f'check-{i}.iso'
    iso.parent.mkdir(exist_ok=True)
    atomic_json(iso.with_suffix('.image.json'), dict(check_disc=True, geometry_from=str(summary)))
    log = iso.with_suffix('.iso.burn.jsonl')
    log.write_text(json.dumps(dict(type='burn_result', result='completed', media='dvd', image=str(iso),
        log_path=str(log), time=1760000000 + i, drive='X:', burner='X:', path='Disc Lab',
        mode='DVD data', disc_id=f'T{i}')) + '\n', encoding='utf-8')
    return run.name

class LoopbackServer(webui.Server):
    def server_bind(self):
        self.server_address = ('127.0.0.1', self.server_address[1])
        super().server_bind()

runs = [prepare(i) for i in range(2)]
backend = webui.Backend(root, drive_provider=lambda: [])
with patch.object(photo, 'lan_ips', return_value=['127.0.0.1']), patch.object(news, 'get_news', return_value={}):
    with LoopbackServer(backend, 0, lan=True) as server:
        atomic_json(root / 'ready.json', dict(port=server.server_port, token=server.token,
                                             runs=runs, files=list(map(str, files))))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        sys.stdin.buffer.read()
        server.shutdown()
        thread.join()
`;

async function waitFor(check, label, timeout = 20000) {
  const deadline = Date.now() + timeout;
  do {
    const value = await check();
    if (value) return value;
    await delay(50);
  } while (Date.now() < deadline);
  throw Error(`Timed out: ${label}`);
}

async function connect(url) {
  const socket = new WebSocket(url);
  await once(socket, 'open');
  const pending = new Map();
  const events = new Map();
  let seq = 0;
  socket.addEventListener('message', ({data}) => {
    const message = JSON.parse(data);
    if (message.method) events.get(message.method)?.(message.params);
    pending.get(message.id)?.(message);
  });
  const cdp = (method, params = {}) => new Promise((done, reject) => {
    const id = ++seq;
    const timeout = setTimeout(() => {
      pending.delete(id);
      reject(Error(`CDP timeout: ${method}`));
    }, method === 'Page.navigate' ? 60000 : 10000);   // a busy disk holds up a new profile's first page
    pending.set(id, message => {
      clearTimeout(timeout);
      pending.delete(id);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else done(message.result);
    });
    socket.send(JSON.stringify({id, method, params}));
  });
  async function js(expression) {
    const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
    return result.result.value;
  }
  return {socket, cdp, js, events};
}

const browserBin = selectBrowser();
assert.ok(browserBin.shell, 'Use chrome-headless-shell for the phone page');
const root = await mkdtemp(join(tmpdir(), 'phone-page-'));
const profile = join(root, 'profile');
const shots = process.env.PHONE_TEST_SHOTS && resolve(process.env.PHONE_TEST_SHOTS);
if (shots) await mkdir(shots, {recursive: true});
const logs = [];
const server = spawn(process.env.PYTHON ?? 'python', ['-X', 'utf8', '-B', '-c', fixture, root], {
  windowsHide: true, env: {...process.env, DISCPROBE_HOME: root, DISC_PROBE_NO_DRIVES: '1',
    DISCPROBE_WORKERS: '2', OPENBLAS_NUM_THREADS: '1', OPENCV_FOR_THREADS_NUM: '2'},
  stdio: ['pipe', 'pipe', 'pipe'],
});
server.stdout.on('data', chunk => logs.push(chunk.toString()));
server.stderr.on('data', chunk => logs.push(chunk.toString()));
server.on('error', error => logs.push(String(error)));
const serverClosed = new Promise(done => server.once('close', done));
let browser, mobile, desktop;

try {
  const {port, token, runs, files} = await waitFor(async () => {
    try { return JSON.parse(await readFile(join(root, 'ready.json'), 'utf8')); }
    catch (error) {
      if (server.exitCode !== null || !server.pid) throw Error(logs.join(''));
      if (error.code !== 'ENOENT') throw error;
    }
  }, 'Disc Lab photos and server', 120000);
  const origin = `http://127.0.0.1:${port}`;
  async function api(path, body) {
    const reply = await fetch(origin + path, {
      headers: {'X-Discprobe-Token': token, 'Content-Type': 'application/json'},
      ...(body && {method: 'POST', body: JSON.stringify(body)}),
    });
    assert.ok(reply.ok, `${path}: ${reply.status} ${reply.ok ? '' : await reply.text()}`);
    return reply.json();
  }

  browser = launchBrowser(browserBin, profile, ['--remote-debugging-port=0', 'about:blank'], {disableGpu: true, stdio: 'ignore'});
  const debugPort = await waitFor(async () => {
    try { return (await readFile(devToolsPortFile(browser), 'utf8')).split(/\r?\n/)[0]; }
    catch { return null; }
  }, 'chrome-headless-shell');
  const debug = `http://127.0.0.1:${debugPort}`;
  const [target] = await fetch(debug + '/json/list').then(r => r.json());
  mobile = await connect(target.webSocketDebuggerUrl);
  const deskTarget = await fetch(debug + '/json/new?about:blank', {method: 'PUT'}).then(r => r.json());
  desktop = await connect(deskTarget.webSocketDebuggerUrl);
  const {cdp, js, events} = mobile;
  await cdp('Page.enable');
  await cdp('Runtime.enable');
  const exceptions = [];
  events.set('Runtime.exceptionThrown', ({exceptionDetails}) => {
    exceptions.push(exceptionDetails.exception?.description || exceptionDetails.text);
  });
  await cdp('Page.setInterceptFileChooserDialog', {enabled: true});
  await cdp('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 5});
  await cdp('Emulation.setEmulatedMedia', {features: [
    {name: 'prefers-color-scheme', value: 'light'}, {name: 'prefers-reduced-motion', value: 'reduce'},
  ]});
  await cdp('Browser.setPermission', {permission: {name: 'camera'}, setting: 'denied', origin});
  const size = (width, height) => cdp('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: true,
    screenOrientation: {type: width > height ? 'landscapePrimary' : 'portraitPrimary', angle: width > height ? 90 : 0},
  });
  const visible = selector => `(() => {
    const r = document.querySelector(${JSON.stringify(selector)})?.getBoundingClientRect();
    return !!r && r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth;
  })()`;
  async function tap(selector, scroll = false) {
    if (scroll) await js(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'center'})`);
    const [x, y, hit] = await js(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)}), r = el.getBoundingClientRect();
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      return [x, y, el.contains(document.elementFromPoint(x, y))];
    })()`);
    assert.ok(hit, `${selector} is covered or outside the viewport`);
    await cdp('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
    await cdp('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  }
  async function chooser(selector) {
    let opened;
    events.set('Page.fileChooserOpened', event => { opened = event; });
    await tap(selector);
    const event = await waitFor(() => opened, `native chooser for ${selector}`);
    assert.ok(event.backendNodeId);
    return event;
  }
  let pausedPost;
  async function shot(lang, name) {
    if (!shots) return;
    await js('document.fonts.ready');
    const {data} = await cdp('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
    await writeFile(join(shots, `${lang}-${name}.png`), Buffer.from(data, 'base64'));
  }
  const overflow = () => js('document.documentElement.scrollWidth - innerWidth');
  async function language(lang) {
    if (lang !== 'en') return;
    const strings = await js(`[document.title, document.body.innerText,
      ...Array.from(document.querySelectorAll('[aria-label]'), el => el.getAttribute('aria-label'))]`);
    assert.doesNotMatch(strings.join('\n'), /\p{Script=Han}/u, 'English page, title and accessibility labels');
  }
  for (const [i, lang] of ['zh', 'en'].entries()) {
    const locale = lang === 'zh' ? 'zh-CN' : 'en-US';
    await size(390, 844);
    await cdp('Emulation.setUserAgentOverride', {
      userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Mobile Safari/537.36',
      acceptLanguage: locale, platform: 'Android',
    });
    const run = runs[i];
    const {burns: [burn]} = await api('/api/photo-burns?run=' + run);
    assert.ok(burn);
    const query = `run=${run}&burn_record=${burn.id}`;
    const {url} = await api('/api/phone-link?' + query);
    await api('/api/photos?' + query);
    const nav = await cdp('Page.navigate', {url});
    assert.equal(nav.errorText, undefined);
    await waitFor(() => js(`document.documentElement?.lang.startsWith('${lang}') && document.querySelector('#link')?.dataset.state === 'ok' && navigator.language === '${locale}'`), 'phone connected');
    assert.equal(await overflow(), 0);
    assert.ok(await js(visible('#camera')), 'shutter visible on first screen');
    assert.ok(await js(visible('#gallery')), 'gallery visible on first screen');
    await shot(lang, '01-open');
    assert.equal(await js("navigator.permissions.query({name:'camera'}).then(p => p.state)"), 'denied');
    await chooser('#camera');
    // The native capture picker is outside CDP. Cancel it without a file and
    // verify the adjacent album works even with camera permission denied.
    assert.equal(await js('document.querySelector("#camera").files.length'), 0);
    await shot(lang, '02-camera-fallback');
    if (i === 1) {
      for (const [w, h] of [[360, 640], [844, 390]]) {
        await size(w, h);
        await js('scrollTo(0, 0)');
        assert.equal(await overflow(), 0);
        assert.ok(await js(visible('#camera')), `${w}x${h} shutter visible`);
        const [finder, controls, problem] = await js(`[document.querySelector('.finder').getBoundingClientRect().bottom,
          document.querySelector('.controls').getBoundingClientRect().top, document.querySelector('#problem').textContent]`);
        assert.ok(finder <= controls + .5, `${w}x${h} controls clear the finder: ${finder} ${controls} ${problem}`);
        await shot(lang, `${w}x${h}`);
      }
      await size(390, 844);
    }

    // Hold the first photo POST so progress and a second selection happen
    // before the simulated rejection. All other requests use the real server.
    await cdp('Fetch.enable', {patterns: [{urlPattern: `${origin}/api/photos?*`, requestStage: 'Request'}]});
    const continued = [];
    events.set('Fetch.requestPaused', event => {
      if (event.request.method === 'POST' && !pausedPost) pausedPost = event.requestId;
      else continued.push(cdp('Fetch.continueRequest', {requestId: event.requestId}));
    });
    const album = await chooser('#gallery');
    assert.equal(album.mode, 'selectMultiple');
    await cdp('DOM.setFileInputFiles', {backendNodeId: album.backendNodeId, files: files.slice(0, 1)});
    const progress = '#transfers [data-stage=uploading] progress';
    await waitFor(() => pausedPost && js(`!!document.querySelector('${progress}')`), 'pending upload');
    assert.ok(await js(visible(progress)), `${lang} upload progress visible from shutter`);
    await shot(lang, '03-uploading');
    const more = await chooser('#gallery');
    await cdp('DOM.setFileInputFiles', {backendNodeId: more.backendNodeId, files: files.slice(1)});
    assert.equal(await js('document.querySelectorAll("#transfers [data-stage=preparing]").length'), 2);
    await cdp('Fetch.fulfillRequest', {requestId: pausedPost, responseCode: 503,
      responseHeaders: [{name: 'Content-Type', value: 'application/json'}],
      body: Buffer.from(JSON.stringify({error: 'Temporary test rejection'})).toString('base64')});
    await cdp('Fetch.disable');
    events.delete('Fetch.requestPaused');
    await Promise.all(continued);
    pausedPost = null;
    const retry = '#transfers [data-stage=error] button:first-child';
    await waitFor(() => js(`!!document.querySelector('${retry}')`), 'retry after upload rejection');
    assert.ok(await js(visible(retry)), `${lang} retry visible from shutter`);
    await shot(lang, '04-failed');
    await language(lang);
    await waitFor(() => js('document.querySelectorAll("#sent [data-stage=waiting]").length === 2'), 'second selection drains after rejection');
    assert.equal((await api('/api/photos?' + query)).photos.length, 2);
    await tap(retry);
    await waitFor(() => js('document.querySelectorAll("#sent [data-stage=waiting]").length === 3'), 'retry reaches the computer');
    assert.equal((await api('/api/photos?' + query)).photos.length, 3);
    await js('document.querySelector("#sent").scrollIntoView({block:"center"})');
    await shot(lang, '05-received');

    await desktop.cdp('Page.navigate', {url: `${origin}/home/?token=${token}#/library`});
    await waitFor(() => desktop.js('document.documentElement?.dataset.navigation === "ready" && document.querySelector("#batch-list .shelf-batch")'), 'desktop library', 60000);
    // Select the calibration that issued the scanned link.
    await desktop.js(`Array.from(document.querySelectorAll('#batch-list .shelf-batch')).find(button => button.title.includes(${JSON.stringify(['RITEKF1', 'MCC 03RG20'][i])})).click()`);
    await desktop.js(`document.querySelector('#library-check-photo').click()`);
    await waitFor(() => desktop.js('!!document.querySelector("#photo-burn-number")'), 'desktop burn selection');
    assert.equal(await desktop.js('document.querySelector("#photo-burn-number").value'), `T${i}`);
    await desktop.js('document.querySelector("#next").click()');
    await cdp('Page.bringToFront');
    await waitFor(() => desktop.js('document.querySelectorAll(".pc-strip .pc-thumb").length === 3'), 'desktop shows three photos');
    await waitFor(() => js('!!document.querySelector("#sent [data-stage=reading]")'), 'phone gets desktop reading state');
    await shot(lang, '06-reading');
    // Two unreadable photos can pause the batch before the third. Follow the phone's instruction once.
    let resumed = false;
    await waitFor(async () => {
      const note = !resumed && await js('document.querySelector("#sent [data-stage=unread]")?.innerText');
      if (note) {
        assert.match(note, lang === 'zh' ? /在电脑上继续读/ : /resume reading on the computer/);
        resumed = await desktop.js(`(() => {
          const button = document.querySelector('.pc-read-rest');
          if (!button || button.hidden || button.disabled) return false;
          button.click();
          return true;
        })()`);
      }
      return js('document.querySelectorAll("#sent :is([data-stage=ok], [data-stage=retake], [data-stage=outlier])").length === 3');
    }, 'phone gets three real read results', 120000);
    await shot(lang, '07-result');
    await language(lang);
    // Per-photo results reach the phone before the reading job exits; wait for the exit.
    const read = await waitFor(async () => {
      const photos = await api('/api/photos?' + query);
      return photos.analysis.state !== 'reading' && photos;
    }, 'desktop reading job finishes', 60000);
    assert.equal(read.analysis.state, 'done');
    console.log(`${lang}: ${read.adoption.state} (${read.photos.map(p => p.status).join(', ')})`);

    const devices = await api('/api/phone-devices?' + query);
    const device = devices.devices.find(device => device.kind === 'phone' && device.photos_sent === 3);
    assert.ok(device);
    assert.equal((await api(`/api/phone-devices/${device.id}/disconnect`, {run, burn_record: burn.id})).disconnected, true);
    assert.equal((await fetch(url)).status, 403, 'service revoked the scanned URL');
    await waitFor(() => js('document.querySelector("#camera")?.disabled && !document.querySelector("#problem")?.hidden'), 'loaded page reports revoked link').catch(async error => {
      const state = await js(`({visibility: document.visibilityState, online: navigator.onLine,
        link: document.querySelector('#link').textContent, problem: document.querySelector('#problem').textContent})`);
      throw Error(`${error.message}: ${JSON.stringify({state, exceptions})}`);
    });
    await js('scrollTo(0, 0)');
    await shot(lang, '08-expired-live');
    for (const [name, path] of [['09-expired-open', url], ['10-wrong-token', origin + '/phone/invalid-token']]) {
      const response = await fetch(path);
      assert.equal(response.status, 403);
      await cdp('Page.navigate', {url: path});
      await waitFor(() => js("['拍照链接已失效', 'no longer works'].every(t => document.body?.innerText.includes(t))"), name);
      await shot(lang, name);
    }
    await desktop.cdp('Page.navigate', {url: 'about:blank'});
    assert.deepEqual(exceptions, [], 'phone page threw no runtime exceptions');
    console.log(`${lang}: native chooser, rejection/retry, 3 photos on desktop, read progress/results, revoked and invalid links`);
  }
} catch (error) {
  if (mobile && shots) {
    const {data} = await mobile.cdp('Page.captureScreenshot', {format: 'png'}).catch(() => ({}));
    if (data) await writeFile(join(shots, 'failure.png'), Buffer.from(data, 'base64'));
  }
  console.error(error, logs.join(''));
  throw error;
} finally {
  desktop?.socket.close();
  await stopBrowser(browser, mobile?.socket);
  server.stdin.end();
  await serverClosed;
  if (browser) removeProfile(profile, root);
  if (shots) await writeFile(join(shots, 'server.log'), logs.join(''));
  removeProfile(root, tmpdir());
}
