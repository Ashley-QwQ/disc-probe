import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const web = new URL('../discprobe/web/', import.meta.url);
const index = await readFile(new URL('home/index.html', web), 'utf8');
const manifest = JSON.parse(await readFile(new URL('gui.json', web), 'utf8'));
const photoFixture = (await readFile(new URL('home/photocal-preview.html', web), 'utf8'))
  .replace("let lang = 'zh', page;", "let lang = new URLSearchParams(location.search).get('lang'), page;")
  .replace('measuredMm: snapshot?.measuredMm,', 'measuredMm: [25.809, 57.34],');
const imported = {id: 'i53-1', name: 'I53-1', s: 'imported', imported: true, image_compatible: true,
  correction_required: true, geo: 'presets/i53-1.json', nominal_mm: [25.809, 57.34]};
// its check disc photos also wrote an angle correction (photo --phi-correction): offered at the burn file, off by default
const measured = {id: 'ritek', name: 'RITEKF1', mid: 'RITEKF1', s: 'good', geo: 'results/run-one',
  photo_phi: {bend_rms_deg: 0.276, n_photos: 3, bins: 19, rms_between_photos_deg: 0.029}};
const starter = {id: 'starter', name: 'Starter', s: 'good', starter: true, geo: 'results/starter-one/starter.json'};
const bootstrap = `<base href="/home/"><script>
  localStorage.setItem('dp-lang', new URLSearchParams(location.search).get('lang'));
  localStorage.setItem('dp-motion', 'off');
  localStorage.setItem('dp-sound', 'off');
  window.fixtureErrors = [];
  addEventListener('unhandledrejection', event => fixtureErrors.push(String(event.reason?.stack ?? event.reason)));
  window.EventSource = class {addEventListener() {} close() {}};
  const fetchNative = fetch.bind(window);
  const json = value => new Response(JSON.stringify(value), {headers: {'Content-Type': 'application/json'}});
  window.previewRequests = [];
  window.fetch = async (url, opts) => {
    const path = new URL(url, document.baseURI);
    if (path.origin !== location.origin) throw Error('External request in preview fixture');
    if (path.pathname === '/api/state') return json({catalogue: {dvd: ${JSON.stringify([imported, measured, starter])}}});
    if (path.pathname === '/api/colour-input') return new Response(null, {status: 204});
    if (path.pathname === '/api/photos') {
      previewRequests.push(path.searchParams.get('run'));
      return json({application: {written: path.searchParams.get('run') === window.adoptedRun, L_mm: 0.42}});
    }
    if (path.pathname === '/api/editor-preview') {
      window.lampRequests = (window.lampRequests ?? 0) + 1;
      if (window.holdLamp) await new Promise(resolve => { window.releaseLamp = resolve; });
      return new Response(window.previewArt, {headers: {'Content-Type': 'image/png'}});
    }
    // the burn file: what /api/run is asked for, then stop there
    if (path.pathname === '/api/design' || path.pathname === '/api/compose') return json({design_npy: 'designs/fixture.npy', textures_used: ['A5', 'B9']});
    if (path.pathname === '/api/run') { (window.runBodies ??= []).push(JSON.parse(opts.body)); return new Response(JSON.stringify({error: 'fixture stop'}), {status: 500}); }
    if (path.pathname.startsWith('/api/')) throw Error('Unexpected core request: ' + path.pathname);
    return fetchNative(url, opts);
  };
  window.previewHandshake = async path => json(path === '/gui.json' ? ${JSON.stringify(manifest)} : {
    api_version: '1.10', capabilities: ${JSON.stringify([...manifest.required_capabilities, ...manifest.optional_capabilities])}
  });
</script>`;
const fixture = index.replace('<head>', '<head>' + bootstrap)
  .replace('await handshake();', 'await handshake(document, window.previewHandshake, {protocol:"http:",search:""});');
const tail = fixture.lastIndexOf('</script>');
const script = `
  const design = await import('./design.js');
  const preview = await import('./preview.js');
  const [imported, measured, starter] = ${JSON.stringify([imported, measured, starter])};
  DATA.dvd = [imported, measured, starter, ...DATA.dvd];
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 200;
  const g = canvas.getContext('2d');
  g.clearRect(0, 0, 200, 200);
  g.fillStyle = '#a8693c';
  g.beginPath(); g.arc(100, 100, 80, 0, 2 * Math.PI); g.fill();
  window.previewArt = await new Promise(resolve => canvas.toBlob(resolve));
  window.fixture = {
    library() { api.goTo('dvd', 0); document.getElementById('library').click(); },
    async work(kind) {
      preview.leave(false);
      const batch = ['imported', 'colour'].includes(kind) ? imported : kind === 'starter' ? starter : measured;
      api.goTo('dvd', DATA.dvd.indexOf(batch));
      window.adoptedRun = kind === 'adopted' ? 'run-one' : kind === 'starter' ? 'starter-one' : null;
      design.start(api, {newPlan: true, fly: false, name: batch.name});
      const actions = design.editorActions();
      await actions.importFiles([new File([window.previewArt], 'Sun.png', {type: 'image/png'}),
        ...(kind === 'grating' ? [new File([window.previewArt], 'Moon.png', {type: 'image/png'})] : [])]);
      const plan = actions.state();
      plan.layers.forEach(layer => Object.assign(layer, {x: 39, y: 0, width: 24}));
      if (kind === 'colour') {
        plan.materials = [{id: 'background', spec: 'B9'}, {id: 'dark', spec: 'A5'}, {id: 'warm', spec: '92'}];
        plan.assignments = [{id: 'colour', layer: plan.layers[0].id, colour: {materials: ['dark', 'warm']}}];
      }
      if (kind === 'grating') {
        plan.groups = [{id: 'group', mode: 'grating', axis: 'x'}];
        plan.layers.forEach((layer, i) => Object.assign(layer, {group: 'group', angle: i * 6, visible: !i}));
      }
      actions.editor.invalidate();
      if (document.getElementById('next').disabled) throw Error('No picture opened: ' + document.querySelector('.toast')?.textContent);
      document.getElementById('next').click();
    },
  };
`;
const server = await serveBrowserFixture(new Map([
  ['/fixture', ['text/html; charset=utf-8', fixture.slice(0, tail) + script + fixture.slice(tail)]],
  ['/home/photo-scale-fixture.html', ['text/html; charset=utf-8', photoFixture]],
]));
const dir = await mkdtemp(join(tmpdir(), 'walk2-browser-'));
const shots = process.env.WALK2_SHOTS;
if (shots) await mkdir(shots, {recursive: true});
let browser, socket, sequence = 0;
const pending = new Map(), failures = [];
const $ = selector => `document.querySelector(${JSON.stringify(selector)})`;
function cdp(method, params = {}) {
  const id = ++sequence;
  const reply = new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
  socket.send(JSON.stringify({id, method, params}));
  return reply;
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}
async function until(probe, label) {
  for (let i = 0; i < 200; i++) {
    if (await probe()) return;
    await delay(50);
  }
  assert.fail(label);
}
async function shot(name) {
  if (!shots) return;
  await evaluate('document.fonts.ready');
  const {data} = await cdp('Page.captureScreenshot', {format: 'png'});
  await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
}
function check(name, actual, expected) {
  try { assert.match(actual, expected); }
  catch { failures.push(`${name}: expected ${expected}, got ${actual}`); }
}
const words = selector => `(${ $(selector)}?.innerText ?? '')`;
const text = selector => evaluate(words(selector));
const previewRight = '.pv .col-r';
async function work(kind) {
  await evaluate(`fixture.work(${JSON.stringify(kind)})`);
  try { await until(() => evaluate('document.documentElement.dataset.mode === "preview"'), `${kind} preview opened`); }
  catch (error) { throw Error(`${error.message}: ${JSON.stringify(await evaluate('({errors: fixtureErrors, mode: document.documentElement.dataset.mode, note: document.querySelector(".toast")?.textContent})'))}`); }
}
try {
  const chosen = selectBrowser();
  assert.ok(chosen.shell, 'Use chrome-headless-shell for this test');
  browser = launchBrowser(chosen, dir, ['--mute-audio', '--remote-debugging-port=0', 'about:blank'],
    {disableGpu: true, windowsHide: true, stdio: 'ignore'});
  let port;
  await until(async () => port = (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0], 'DevTools port');
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const {id, result, error} = JSON.parse(data), reply = pending.get(id);
    if (!reply) return;
    pending.delete(id);
    if (error) reply.reject(Error(JSON.stringify(error))); else reply.resolve(result);
  };
  await cdp('Emulation.setDeviceMetricsOverride', {width: 1440, height: 900, deviceScaleFactor: 1, mobile: false});
  for (const lang of ['zh', 'en']) {
    const en = lang === 'en';
    await cdp('Page.navigate', {url: `${server.origin}/fixture?mock&lang=${lang}`});
    await until(() => evaluate('!!window.fixture'), 'home fixture ready');
    await evaluate('fixture.library()');
    await shot(`12-library-${lang}`);
    const library = await text('#why');
    check(`12 library ${lang}`, library, en ? /check disc.*measure this batch with DP/i : /检查盘.*用 DP 实测这批/);
    check(`12 library action ${lang}`, await text('#next-text'), en ? /measure this batch with DP \(optional\)/i : /用 DP 实测这批（可选）/);

    await work('imported');
    await evaluate(`${$('.pv [data-v=design]')}.click()`);
    assert.equal(await evaluate(`!!${$('.pv [data-a="photophi"]')}`), false);
    await shot(`12-imported-${lang}`);
    check(`12 preview ${lang}`, await text(previewRight), en ? /make the burn file directly.*check disc.*measure this batch with DP/is : /直接生成成品.*检查盘.*用 DP 实测这批/s);
    assert.equal(await evaluate(`!!${$('.pv [data-a=checkdisc]')}`), false);
    assert.equal(await evaluate('previewRequests.length'), 0);

    await work('adopted');
    await until(() => evaluate(`!!${$('.pv-checkdisc h3')}`), 'check disc status appeared');
    await evaluate(`${$('.pv [data-v=design]')}.click()`);
    await shot(`15-adopted-${lang}`);
    check(`15 adopted ${lang}`, await text('.pv-checkdisc'), en ? /Check complete.*Photo correction applied to this batch.*make another check disc/is : /检查完成.*已用照片校正这批盘的偏移.*重新生成检查盘/s);
    check(`15 same batch ${lang}`, (await evaluate('previewRequests')).join(','), /^run-one$/);
    if (!en) {
      // ticked, the burn file asks for the photos' correction; unticked, it does not
      await until(() => evaluate(`!!${$('.pv [data-a="photophi"]')} && !${$('#next')}.disabled`), 'burn file can be made');
      await evaluate(`${$('.pv [data-a="photophi"]')}.click()`);
      await evaluate('window.runBodies = []');
      await evaluate(`${$('#next')}.click()`);
      await until(() => evaluate('window.runBodies.length === 1'), 'burn file asked for (ticked)');
      assert.equal(await evaluate('window.runBodies[0].args.photo_phi'), true);
      assert.equal(await evaluate('window.runBodies[0].args.geo'), 'results/run-one');
      await until(() => evaluate(`${$('.pv [data-a="photophi"]')}?.disabled === false && !${$('#next')}.disabled`), 'burn file stopped');
      await evaluate(`${$('.pv [data-a="photophi"]')}.click()`);
      await until(() => evaluate(`${$('.pv [data-a="photophi"]')}?.checked === false`), 'unticked');
      await evaluate(`${$('#next')}.click()`);
      await until(() => evaluate('window.runBodies.length === 2'), 'burn file asked for (unticked)');
      assert.equal(await evaluate('"photo_phi" in window.runBodies[1].args'), false);
    }
    await work('starter');
    await until(() => evaluate(`!!${$('.pv-checkdisc h3')}`), 'starter check status appeared');
    check(`15 adopted starter ${lang}`, await text('.pv-checkdisc h3'), en ? /^Check complete$/ : /^检查完成$/);
    check(`15 starter run ${lang}`, (await evaluate('previewRequests')).join(','), /^run-one,starter-one$/);
    await work('mono');
    await until(() => evaluate(`!!${$('.pv-checkdisc h3')}`), 'unchecked status appeared');
    check(`15 unchecked ${lang}`, await text('.pv-checkdisc h3'), en ? /Picture bent\? Burn a check disc/ : /图歪了？刻一张检查盘/);
    check(`13 monochrome ${lang}`, await text(previewRight), en ? /Two tones with dithering for greys/ : /深浅两色，抖动模拟灰度/);
    // the photos' angle correction: offered for this measurement, unticked; ticking it is kept for the burn file
    check(`phi offered ${lang}`, await text('.pv-phi'), en ? /^Use the angle correction from the photos \(optional\)$/ : /^用照片读出的角度修正（可选）$/);
    assert.equal(await evaluate(`${$('.pv [data-a="photophi"]')}.checked`), false);
    await evaluate(`${$('.pv [data-a="photophi"]')}.click()`);
    await until(() => evaluate(`${$('.pv [data-a="photophi"]')}?.checked === true`), 'photo correction ticked');
    check(`phi details ${lang}`, await evaluate(`${$('.pv-phi + .pv-more .note')}.textContent`),
      en ? /about 0\.28° rms.*includes the automatic adjustment.*untested.*off by default/ : /约 0\.28° rms.*已含自动修正.*未验证.*默认不用/);
    await evaluate(`${$('.pv [data-a="photophi"]')}.click()`);
    // the check disc's rings: unticked, nothing is sent; ticked, the job asks for it
    for (const ticked of [false, true]) {
      if (ticked) await evaluate(`${$('.pv [data-check-safe]')}.click()`);
      await until(() => evaluate(`${$('.pv [data-check-safe]')}?.checked === ${ticked}`), 'rings choice shown');
      await shot(`rings-${ticked}-${lang}`);
      await evaluate(`window.runBodies = []; ${$('.pv [data-a=checkdisc]')}.click()`);
      await until(() => evaluate('window.runBodies.length === 1'), 'check disc asked for');
      assert.deepEqual(await evaluate('[window.runBodies[0].action, window.runBodies[0].args.dsv_safe ?? null]'), ['checkdisc', ticked || null]);
      await until(() => evaluate(`!!${$('.pv [data-a=checkdisc]')}`), 'check disc stopped');
    }
    await evaluate(`${$('.pv [data-check-safe]')}.click()`);

    await work('grating');
    await evaluate(`${$('.pv [data-v=design]')}.click()`);
    await shot(`13-grating-${lang}`);
    check(`13 grating ${lang}`, await text(previewRight), en ? /grating card.*2 viewing angles/i : /光栅卡.*2 个角度/);
    assert.equal(await evaluate(`!!${$('.pv [data-a="photophi"]')}`), false);

    await evaluate(`(() => { if (window.discAt) return; window.discAt = []; const draw = CanvasRenderingContext2D.prototype.drawImage;
      CanvasRenderingContext2D.prototype.drawImage = function (...a) {
        if (a.length === 5 && a[2] > 0 && this.canvas.closest?.('.pv .cv')) window.discAt.push(a.slice(1).map(v => Math.round(v * 10) / 10));
        return draw.apply(this, a); }; })()`);
    await work('colour');
    const note = words('.pv .cv-note');
    await until(() => evaluate(`${note}.includes(${JSON.stringify(en ? 'Simulated light' : '模拟灯光')}) && window.lampRequests > 0 && !/Preparing|正在准备/.test(${note})`), 'first lamp frame');
    await shot(`13-colour-${lang}`);
    check(`13 colour ${lang}`, await text(previewRight), en ? /selected textures.*3/i : /所选纹理.*3/);
    await evaluate(`document.querySelector('.pv [data-a="experimental"]').click()`);
    check(`13 colour switched to mono ${lang}`, await text(previewRight), en ? /Two tones with dithering for greys/ : /深浅两色，抖动模拟灰度/);
    await evaluate(`document.querySelector('.pv [data-a="experimental"]').click()`);
    await until(() => evaluate(`!(/Preparing|正在准备/.test(${note}))`), 'colour lamp frame restored');
    await evaluate(`window.holdLamp = true; ${$('.pv .pv-sun')}.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true}))`);
    await until(() => evaluate('!!window.releaseLamp'), 'next lamp request held');
    await shot(`17-lamp-${lang}`);
    check(`17 frame already visible ${lang}`, await text('.pv .cv-note'), en ? /Refining…/ : /正在细化…/);
    await evaluate('window.holdLamp = false; window.releaseLamp()');
    // the disc lies between the view switch and the words, and a status that comes and goes never moves it (review 11)
    const disc = await evaluate(`(() => { const c = document.querySelector('.pv .cv').getBoundingClientRect(), box = s => document.querySelector('.pv ' + s).getBoundingClientRect();
      const all = [...new Set(window.discAt.map(String))], [, y, , h] = window.discAt.at(-1);
      return {places: all.length, above: y - (box('.viewsw').bottom - c.top), below: box('.cv-note').top - c.top - y - h}; })()`);
    // the flat picture is composed in a worker on the way in: the same pixels and slots as composing it here (review 17)
    const sketch = await evaluate(`(async () => { const ed = (await import('./design.js')).editorActions().editor;
      const made = await ed.sketch(1200), here = ed.preview(1200, true), px = c => c.getContext('2d').getImageData(0, 0, 1200, 1200).data;
      const a = px(made.canvas), b = px(here), slots = new Set(ed.labelCache.labels); let differ = 0;
      for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) differ++;
      return {differ, slots: made.slots.length === slots.size && made.slots.every(s => slots.has(s)), kept: ed.sketch(1200) === ed.sketch(1200)}; })()`);
    assert.deepEqual(sketch, {differ: 0, slots: true, kept: true});
    assert.equal(disc.places, 1, `the disc moved: ${JSON.stringify(disc)}`);
    assert.ok(disc.above >= 9.5 && disc.below >= 9.5, `the controls cover the disc: ${JSON.stringify(disc)}`);

    await cdp('Page.navigate', {url: `${server.origin}/home/photo-scale-fixture.html?lang=${lang}`});
    await until(() => evaluate(`!!${$('.pc-range text')}`), 'photo scale mounted');
    await shot(`18-radius-${lang}`);
    const overlap = await evaluate(`(() => {
      const labels = [...document.querySelectorAll('.pc-range text')].map(el => el.getBBox());
      return labels.flatMap((a, i) => labels.slice(i + 1).filter(b => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height)).length;
    })()`);
    check(`18 radius labels ${lang}`, String(overlap), /^0$/);
    assert.match(await evaluate(`${$('.pc-range')}.textContent`), /25\.809/);
    assert.match(await evaluate(`${$('.pc-range')}.textContent`), /57\.34/);
  }
  assert.deepEqual(failures, []);
  console.log('PASS: imported and measured batches, three burn modes, lamp status and photo scale in zh and en');
} finally {
  socket?.close();
  await stopBrowser(browser);
  await server.close();
  await rm(dir, {recursive: true, force: true, maxRetries: 5});
}
