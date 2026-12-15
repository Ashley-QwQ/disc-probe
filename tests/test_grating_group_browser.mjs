// A grating layer group in the editor, end to end through Disc Lab (a virtual drive): two pictures -> Ctrl-click both ->
// group -> grating effect -> angles -> the export page runs the real `gratingcard` job (about 3 minutes, a 4 GB ISO
// in the temporary workspace) -> the burn page. Nothing is burned. Put TEMP on a drive with 5 GB free.
// GRATING_SHOTS=<folder> keeps screenshots of the settled previews and viewing guides.
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import assert from 'node:assert/strict';
import {execFileSync, spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {delimiter, dirname, join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {fileURLToPath} from 'node:url';

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const temp = await mkdtemp(join(tmpdir(), 'grating-group-'));
const shots = process.env.GRATING_SHOTS;
if (shots) await mkdir(shots, {recursive: true});
const python = process.env.PYTHON ?? 'python';
const chosen = selectBrowser({legacy: ['KIT_TEST_BROWSER']});
assert.ok(chosen.shell, 'The grating test requires chrome-headless-shell');
console.log('Browser:', chosen.executable);
const profile = join(temp, 'browser');

async function waitFor(probe, name, ms = 40000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const value = await probe();
    if (value) return value;
    await delay(100);
  }
  throw Error(name);
}
let socket, seq = 0, browser;
const pending = new Map();
function cdp(method, params = {}) {
  const id = ++seq;
  const result = new Promise((ok, fail) => pending.set(id, {resolve: ok, reject: fail}));
  socket.send(JSON.stringify({id, method, params}));
  return result;
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description ?? result.exceptionDetails?.text);
  return result.result.value;
}
async function until(expression, name, ms) {
  // a page still loading has no document yet: not ready, not an error
  try { return await waitFor(() => evaluate(`(() => { try { return (${expression}); } catch { return false; } })()`), name, ms); }
  catch (error) {
    const state = await evaluate(`({mode: document.documentElement.dataset.mode, errors: window.gcErrors,
      next: document.getElementById("next-text")?.textContent, why: document.getElementById("next-why")?.textContent,
      text: document.querySelector(".ws")?.innerText.slice(0, 1500)})`).catch(() => null);
    throw Error(name + ': ' + JSON.stringify(state), {cause: error});
  }
}
const viewport = (width, height, mobile = false) =>
  cdp('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile});
async function capture(name) {
  if (!shots) return;
  await evaluate('document.fonts.ready');
  await delay(300);
  const result = await cdp('Page.captureScreenshot', {format: 'png', captureBeyondViewport: false});
  await writeFile(join(shots, name + '.png'), Buffer.from(result.data, 'base64'));
}
async function captureThemes(name) {
  if (!shots) return;
  await capture(name + '-paper-zh');
  await evaluate(`document.documentElement.dataset.theme = 'dark'`);
  await capture(name + '-dark-zh');
  await evaluate(`document.documentElement.dataset.theme = 'light'`);
}
const preview = `document.querySelector('.grating-preview')`;
async function settledPreview(angle) {
  const label = (angle > 0 ? '+' : '') + angle + '°';
  await evaluate(`(() => {
    const slider = ${preview}.querySelector('input');
    slider.value = ${angle};
    slider.dispatchEvent(new Event('input', {bubbles: true}));
  })()`);
  await until(`${preview}.dataset.quality === 'fine' &&
    ${preview}.querySelector('.grating-frame-status').textContent.endsWith(' · ${label}')`, 'fine preview ' + label, 90000);
  await evaluate(`Promise.all([...${preview}.querySelectorAll('img')].map(image => image.decode()))`);
}
async function checkCaptionAlignment() {
  const sizes = await evaluate(`(() => {
    const el = ${preview};
    const bounds = selector => [...el.querySelectorAll(selector)].map(node => node.getBoundingClientRect());
    const [left, right] = bounds('figcaption');
    const [target, model] = bounds('.grating-frames img');
    return {captionTop: left.top-right.top, captionHeight: left.height-right.height,
      imageTop: target.top-model.top, overflow: el.scrollWidth-el.clientWidth,
      pageOverflow: document.scrollingElement.scrollWidth-innerWidth};
  })()`);
  for (const n of Object.values(sizes)) assert.ok(Math.abs(n) <= 1, JSON.stringify(sizes));
}
const metrics = () => evaluate(`[... ${preview}.querySelectorAll('.grating-metrics li')].map(li => li.textContent)`);
async function saveDesign(name) {
  if (!shots) return;
  const text = await evaluate(`(async () => {
    const {editorActions} = await import('./design.js');
    return editorActions().projectText({grating: true});
  })()`);
  await writeFile(join(shots, name + '.discdesign'), text);
}
async function checkAnglePreview() {
  const motion = value => cdp('Emulation.setEmulatedMedia', {features: value ? [{name: 'prefers-reduced-motion', value}] : []});
  await motion('no-preference');                          // Play is off with reduced motion, which this desktop may ask for
  await evaluate(`document.querySelector('[data-grating-view="preview"]').click()`);
  await until(`document.querySelector('.grating-preview')?.dataset.quality === 'fine'`, 'initial fine grating view', 90000);
  // left alone, Play sweeps three rounds and stops by itself where it began
  const tilt = await evaluate(`${preview}.querySelector('input').valueAsNumber`), playWord = await evaluate(`${preview}.querySelector('[data-grating-play]').textContent`);
  await evaluate(`${preview}.querySelector('[data-grating-play]').click()`);
  assert.notEqual(await evaluate(`${preview}.querySelector('[data-grating-play]').textContent`), playWord);
  await until(`${preview}.querySelector('input').valueAsNumber !== ${tilt}`, 'grating playback advances');
  await until(`${preview}.querySelector('[data-grating-play]').textContent === '${playWord}'`, 'grating playback stops by itself', 45000);
  assert.ok(Math.abs(await evaluate(`${preview}.querySelector('input').valueAsNumber`) - tilt) < .01);
  await until(`${preview}.dataset.quality === 'fine'`, 'fine grating view after playback', 90000);
  await motion(null);
  const slider = await evaluate(`(() => {
    const panel = document.querySelector('.grating-preview'), slider = panel.querySelector('input');
    slider.scrollIntoView({block: 'center'});
    const {x,y,width,height} = slider.getBoundingClientRect();
    window.gratingFrames = [];
    new MutationObserver(() => {
      const image = panel.querySelectorAll('img')[1], status = panel.querySelector('.grating-frame-status');
      gratingFrames.push([panel.dataset.quality, status.textContent, image.src]);
    }).observe(panel, {attributes:true, attributeFilter:['data-quality']});
    return {x, y:y+height/2, width, accent:getComputedStyle(slider).accentColor};
  })()`);
  assert.notEqual(slider.accent, 'auto');
  const input = (type, x, buttons) => cdp('Input.dispatchMouseEvent', {type, x, y:slider.y, button: 'left', buttons, clickCount:1});
  await input('mousePressed', slider.x+slider.width*.32, 1);
  await input('mouseMoved', slider.x+slider.width*.72, 1);
  await input('mouseReleased', slider.x+slider.width*.72, 0);
  await until(`gratingFrames.some(([kind, text]) => kind === 'quick' && /快帧/.test(text)) &&
    gratingFrames.some(([kind, text]) => kind === 'fine' && /精细帧 · \\+/.test(text))`, 'drag quick and settled fine grating frames');
  const rendered = await evaluate(`Promise.all(['quick','fine'].map(async kind => {
    const [,text,src] = gratingFrames.findLast(([quality]) => quality === kind);
    const image = new Image(); image.src = src; await image.decode();
    return {text, size: Math.max(image.naturalWidth,image.naturalHeight)};
  }))`);
  assert.ok(rendered[0].size <= 80 && rendered[1].size > 80 && rendered[1].size <= 320, JSON.stringify(rendered));
  assert.equal(await evaluate(`document.querySelectorAll('.grating-metrics li').length`), 2);
  const values = await metrics();
  console.log('3 o’clock:', values);
  assert.ok(values.every(value => !value.includes('对比度偏低')), JSON.stringify(values));
  assert.ok(values.every(value => /串扰 第 [12] 张 \d+%/.test(value)), JSON.stringify(values));
  for (const [index, angle] of [0, 6].entries()) {
    await settledPreview(angle);
    assert.deepEqual(await evaluate(`[...${preview}.querySelectorAll('figcaption')].map(node => node.textContent)`),
      [`目标 · 第 ${index+1} 张`, '模型预测，不是照片。']);
    await checkCaptionAlignment();
    await evaluate(`${preview}.scrollIntoView({block:'center', behavior:'instant'})`);
    await captureThemes(index ? 'grating-preview-angle2' : 'grating-preview');
  }
  await evaluate(`document.getElementById('lang').click()`);
  await viewport(390, 844, true);
  await until(`document.querySelector('[data-grating-view="preview"]')?.textContent === 'Preview'`, 'narrow English preview');
  await evaluate(`document.querySelector('.ed-panel-picker [data-panel="tone"]').click()`);
  await until(`${preview}.querySelector('img').getBoundingClientRect().width > 0`, 'visible phone preview');
  await checkCaptionAlignment();
  assert.equal(await evaluate(`${preview}.querySelectorAll('figcaption')[1].textContent`), 'Model prediction, not a photo.');
  await evaluate(`${preview}.scrollIntoView({block:'center', behavior:'instant'})`);
  await capture('grating-preview-narrow-en');
  await evaluate(`document.querySelector('.ed-panel-picker [data-panel="tone"]').click()`);
  await viewport(1440, 900);
  await evaluate(`document.getElementById('lang').click()`);
}
async function open(url, {theme, lang, batch}) {
  await cdp('Page.navigate', {url: 'about:blank'});
  const {identifier} = await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `
    localStorage.setItem('dp-theme', ${JSON.stringify(theme)});
    localStorage.setItem('dp-lang', ${JSON.stringify(lang)});
    ${batch ? `localStorage.setItem('dp-batch', ${JSON.stringify(batch)});` : ''}
    localStorage.setItem('dp-disc-kind', '["dvd","-R"]');
    window.gcErrors = [];
    // The browser's benign ResizeObserver loop notice shows up after the narrow-screen screenshots resize the view.
    addEventListener('error', event => { if (!/^ResizeObserver loop/.test(event.message)) gcErrors.push(event.message); });
    addEventListener('unhandledrejection', event => gcErrors.push(String(event.reason)));`});
  const nav = await cdp('Page.navigate', {url});
  assert.equal(nav.errorText, undefined);
  return identifier;
}
async function picture(path, draw) {
  const data = await evaluate(`(() => { const c = document.createElement('canvas'); c.width = 240; c.height = 180;
    const g = c.getContext('2d'); ${draw}; return c.toDataURL('image/png').split(',')[1]; })()`);
  await writeFile(path, Buffer.from(data, 'base64'));
}

async function placeLayers(x, y) {
  for (const i of [0, 1]) {
    await evaluate(`document.querySelectorAll('.lay')[${i}].click()`);
    await until(`document.querySelector("input[data-k='x']")`, 'layer controls');
    await evaluate(`(() => { for (const [k, v] of [["x", ${x}], ["y", ${y}], ["width", 24]]) {
      const input = document.querySelector("input[data-k='" + k + "']");
      input.value = String(v); input.dispatchEvent(new Event("input", {bubbles: true}));
    } })()`);
  }
}

async function checkMotion(third) {
  const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const change = (selector, value) => evaluate(`(() => {
    const input = document.querySelector(${JSON.stringify(selector)});
    input.value = ${JSON.stringify(String(value))};
    input.dispatchEvent(new Event('input', {bubbles:true}));
  })()`);
  await click('[data-effect="motion"]');
  await until(`document.querySelector('[data-span="0"]')`, 'motion edit controls');
  await change('.fbar [data-k="width"]', 2);
  await click('.grating-panel [data-add]');
  const {root} = await cdp('DOM.getDocument');
  const {nodeId} = await cdp('DOM.querySelector', {nodeId:root.nodeId, selector:'.grating-panel input[type="file"]'});
  await cdp('DOM.setFileInputFiles', {nodeId, files:[third]});
  await until(`document.querySelectorAll('[data-frame]').length === 3`, 'three motion states');
  await click('[data-frame="0"]');
  const last = await evaluate(`document.querySelector('[data-span="1"]').value`);
  await change('[data-span="1"]', 1);
  assert.match(await evaluate(`document.querySelector('[data-grating-problem]').textContent`), /至少占 3 个视角/);
  await click('[data-grating-view="preview"]');
  assert.equal(await evaluate(`document.querySelector('[data-motion-solve]').disabled`), true);
  await click('[data-grating-view="edit"]');
  await change('[data-span="1"]', last);
  await captureThemes('grating-motion-edit-wide');
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'no-preference'}]});
  await click('[data-grating-view="preview"]');
  await click('[data-motion-solve]');
  await until(`document.querySelector('.grating-motion-image img')?.naturalWidth > 0`, 'motion model prediction', 120000);
  const slider = `document.querySelector('.grating-motion-preview input')`;
  const flatView = await evaluate(`${slider}.valueAsNumber`);
  await click('[data-motion-play]');
  await until(`${slider}.valueAsNumber !== ${flatView}`, 'motion playback advances');
  await click('[data-motion-play]');
  const motionFrom = await evaluate(`${slider}.valueAsNumber`), motionWord = await evaluate(`document.querySelector('[data-motion-play]').textContent`);
  await click('[data-motion-play]');
  await until(`${slider}.valueAsNumber !== ${motionFrom}`, 'motion playback starts again');
  await until(`document.querySelector('[data-motion-play]').textContent === '${motionWord}'`, 'motion playback stops by itself', 45000);
  assert.equal(await evaluate(`${slider}.valueAsNumber`), motionFrom);
  await click('[data-motion-flat]');
  assert.equal(await evaluate(`${slider}.valueAsNumber`), flatView);
  await captureThemes('grating-motion-preview-wide');
  await evaluate(`document.getElementById('lang').click()`);
  await viewport(390, 844, true);
  await click('.ed-panel-picker [data-panel="tone"]');
  await until(`document.querySelector('[data-motion-flat]')?.textContent === 'Lay flat'`, 'narrow English motion preview');
  await click('[data-motion-flat]');
  assert.match(await evaluate(`document.querySelector('.grating-motion-preview').textContent`), /Model prediction, not a photo/);
  await capture('grating-motion-preview-narrow-en');
  await click('[data-grating-view="edit"]');
  await capture('grating-motion-edit-narrow-en');
  await click('.ed-panel-picker [data-panel="tone"]');
  await viewport(1440, 900);
  await evaluate(`document.getElementById('lang').click()`);
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});
  await click('[data-frame="2"]');
  await click('.grating-panel [data-remove]');
  await click('[data-effect="flip"]');
  await placeLayers(39, 0);
}

let server;
try {
  browser = launchBrowser(chosen, profile, ['--mute-audio', '--disable-component-update', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu: true, windowsHide: true, stdio: 'ignore', env: {...process.env, TEMP: temp, TMP: temp}});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0],
    'Browser did not start');
  const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data), reply = pending.get(message.id);
    if (!reply) return;
    pending.delete(message.id);
    if (message.error) reply.reject(Error(JSON.stringify(message.error))); else reply.resolve(message.result);
  };
  await cdp('Page.enable'); await cdp('DOM.enable');
  await viewport(1440, 900);
  await cdp('Emulation.setEmulatedMedia', {features: [{name: 'prefers-reduced-motion', value: 'reduce'}]});

  // Disc Lab: one drive holding a blank RITEKF1 DVD-R, and that batch measured (tests/newplan_lab_fixture.py)
  const root = join(temp, 'lab'), localTemp = join(root, 'tmp');
  execFileSync(python, ['-B', '-X', 'utf8', 'tests/newplan_lab_fixture.py', root, 'blank'],
    {cwd: repo, env: {...process.env, TEMP: temp, TMP: temp}, windowsHide: true});
  const batch = JSON.parse(await readFile(join(root, 'history.json'), 'utf8'));
  await mkdir(localTemp);
  server = spawn(python, ['-B', '-X', 'utf8', '-m', 'discprobe', 'webui', '--new-instance', '--local-only', '--port', '0'], {
    cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
    env: {...process.env, TEMP: localTemp, TMP: localTemp, DISCPROBE_HOME: root, DISCPROBE_DISCLAB: root, DISCLAB_ROOT: repo,
      DISC_PROBE_NO_DRIVES: '0', PYTHONPATH: [join(repo, 'disclab', 'boot'), repo].join(delimiter),
      PYTHONIOENCODING: 'utf-8', DISCPROBE_PLAIN: '1'}});
  let stdout = '', stderr = '';
  server.stdout.on('data', d => stdout += d); server.stderr.on('data', d => stderr += d);
  const url = await waitFor(() => {
    if (server.exitCode !== null) throw Error(stderr);
    return stdout.match(/http:\/\/127\.0\.0\.1:\d+\/home\/\?token=[\w-]+/)?.[0];
  }, 'Lab server did not answer');

  globalThis.labUrl = url; globalThis.labLog = () => `${stdout}
--- stderr ---
${stderr}`;
  let setup = await open(url, {theme: 'light', lang: 'zh', batch});
  await until(`document.documentElement.dataset.navigation === "ready" && document.getElementById("next")?.disabled === false`, 'lobby');
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "newplan" && document.getElementById("next")?.disabled === false`, 'new work page');
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "design" && document.querySelector(".f-img")`, 'editor', 60000);

  // The letter and the star occupy disjoint halves of the same frame.
  const letter = join(temp, 'A.png'), star = join(temp, 'Star.png');
  await picture(letter, `g.fillStyle = '#fdd38a';
    g.beginPath(); g.moveTo(12, 150); g.lineTo(49, 30); g.lineTo(77, 30); g.lineTo(114, 150);
    g.lineTo(86, 150); g.lineTo(79, 126); g.lineTo(46, 126); g.lineTo(39, 150);
    g.closePath(); g.moveTo(53, 103); g.lineTo(73, 103); g.lineTo(63, 66); g.closePath();
    g.fill('evenodd');`);
  await picture(star, `g.fillStyle = '#a4e6ee';
    g.beginPath(); g.moveTo(178, 30); g.lineTo(190, 76); g.lineTo(230, 90);
    g.lineTo(190, 104); g.lineTo(178, 150); g.lineTo(166, 104); g.lineTo(126, 90);
    g.lineTo(166, 76); g.closePath(); g.fill();`);
  const {root: dom} = await cdp('DOM.getDocument');
  const {nodeId} = await cdp('DOM.querySelector', {nodeId: dom.nodeId, selector: '.f-img'});
  await cdp('DOM.setFileInputFiles', {nodeId, files: [letter, star]});
  await until(`document.querySelectorAll(".lay").length === 2`, 'two layers');
  assert.match(await evaluate(`document.querySelector(".grp-hint")?.textContent ?? ""`), /Ctrl/);
  // each one where the card goes, through the floating bar: 24 mm wide at 39 mm right of the centre
  const rows = `[...document.querySelectorAll(".lay")]`;
  await placeLayers(39, 0);
  // pick both (Ctrl-click), group them, choose the grating effect
  await evaluate(`${rows}[0].click()`);
  await evaluate(`${rows}[1].dispatchEvent(new MouseEvent("click", {bubbles: true, ctrlKey: true}))`);
  await until(`document.querySelector(".grp-make")`, 'group button');
  await evaluate(`document.querySelector(".grp-make").click()`);
  await until(`document.querySelectorAll(".grp .lay").length === 2`, 'grouped');
  assert.match(await evaluate(`document.querySelector(".grp-name").textContent`), /组 1/);
  await captureThemes('grating-effects');
  await evaluate(`document.querySelector('[data-effect="flip"]').click()`);
  await until(`document.querySelectorAll('[data-frame]').length === 2`, 'grating frame tabs');
  const angles = `(await import('./design.js')).editorActions().state().layers.slice().reverse().map(layer => layer.angle)`;
  const sees = `[...document.querySelectorAll('.grp [data-a="see"]')]`;
  assert.deepEqual(await evaluate(`(async () => ${angles})()`), [0, 6]);
  // one picture is on the canvas at a time; both go to the disc
  assert.deepEqual(await evaluate(`${sees}.map(b => b.getAttribute("aria-pressed"))`), ['true', 'false']);
  await evaluate(`${sees}[1].click()`);
  assert.deepEqual(await evaluate(`${sees}.map(b => b.getAttribute("aria-pressed"))`), ['false', 'true']);
  // a repeated angle is said at once, in the core's words, while the field keeps its focus; then mended
  const type = (value) => evaluate(`(() => { const input = document.querySelector('[data-grating-angle]'); input.focus(); input.value = ${JSON.stringify(value)};
    input.dispatchEvent(new Event("input", {bubbles: true})); })()`);
  await type('0');
  assert.match(await evaluate(`document.querySelector('[data-grating-problem]').textContent`), /不同的目标倾角/);
  assert.equal(await evaluate(`document.activeElement.matches('[data-grating-angle]')`), true);
  await type('1');
  assert.match(await evaluate(`document.querySelector('[data-grating-problem]').textContent`), /可能会串/);
  await type('6');
  assert.equal(await evaluate(`document.querySelector('[data-grating-problem]').textContent`), '');
  // undo goes back through the angle edit to the group without an effect; redo comes back to the same card
  await evaluate('document.activeElement.blur()');
  const key = (k, shift) => evaluate(`document.dispatchEvent(new KeyboardEvent("keydown", {key: ${JSON.stringify(k)}, ctrlKey: true, shiftKey: ${shift}, bubbles: true}))`);
  for (let i = 0; i < 6 && await evaluate(`!!document.querySelector('[data-frame]')`); i++) await key('z', false);
  assert.equal(await evaluate(`!!document.querySelector('[data-frame]')`), false);
  for (let i = 0; i < 6 && !await evaluate(`(async () => (${angles})[1] === 6 && !!document.querySelector('[data-frame]'))()`); i++) await key('Z', true);
  assert.deepEqual(await evaluate(`(async () => ${angles})()`), [0, 6]);
  await captureThemes('grating-flip-edit');
  await checkAnglePreview();
  await saveDesign('three-oclock');
  // Editor coordinates grow down the canvas. Negative Y puts the artwork at 12 o'clock.
  await placeLayers(0, -39);
  await until(`${preview}.dataset.quality === 'fine' &&
    [...${preview}.querySelectorAll('.grating-warning')].some(w => w.textContent.includes('对比度偏低'))`,
    'low contrast with the same design at 12 o’clock', 90000);
  console.log('12 o’clock:', await metrics());
  await saveDesign('twelve-oclock');
  await settledPreview(0);
  await evaluate(`${preview}.scrollIntoView({block:'center', behavior:'instant'})`);
  await captureThemes('grating-preview-low-contrast');
  await evaluate(`document.querySelector('[data-grating-view="edit"]').click()`);
  await placeLayers(39, 0);
  const third = join(temp, 'Keyframe.png');
  await picture(third, `g.fillStyle = '#eee'; g.fillRect(25, 70, 190, 25);`);
  await checkMotion(third);

  // the export page makes the file through `gratingcard`
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "preview" && document.getElementById("next")?.disabled === false`, 'export page', 60000);
  // a new work has no batch yet: Next goes to the shelf, which takes the drive's measured batch, and comes back
  // (the fixture's other batch, "History DVD+R", has a synthetic geometry the image writer cannot use)
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "" && document.getElementById("name")?.title`, 'shelf', 60000);
  for (let i = 0; i < 12 && !await evaluate(`/RITEKF1 DVD-R/.test(document.getElementById("name").title) && !document.getElementById("indrive").hidden === false`); i++) {
    if (await evaluate(`/RITEKF1 DVD-R/.test(document.getElementById("name").title)`)) break;
    await evaluate('document.getElementById("batch-next").click()');
    await delay(400);
  }
  assert.match(await evaluate(`document.getElementById("name").title`), /RITEKF1 DVD-R/);
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "design" || document.documentElement.dataset.mode === "preview"`, 'back from the shelf', 60000);
  for (let i = 0; i < 3 && !await evaluate(`!!document.querySelector(".pv-bar")`); i++) {
    await until(`document.getElementById("next")?.disabled === false`, 'next ready', 60000);
    await evaluate('document.getElementById("next").click()');
    await delay(1500);
  }
  await until(`document.querySelector(".pv-bar")?.getAttribute("aria-valuenow") > 0`, 'progress from the core', 300000);
  const jobs = await fetch(new URL('/api/state', url)).then(r => r.json()).then(s => s.jobs.filter(j => j.action === 'gratingcard'));
  assert.equal(jobs.length, 1);
  // the core gets the box where the pictures sat: 24 mm wide, centred 39 mm right of the disc centre
  const {args} = jobs[0];
  assert.deepEqual(args.angles, [0, 6]); assert.equal(args.axis, 'x'); assert.equal(args.pictures.length, 2);
  assert.ok(Math.abs(args.width - 24) < 0.13 && Math.abs(args.centre[0] - 39) < 0.07 && Math.abs(args.centre[1]) < 0.07, JSON.stringify(args));
  const get = path => fetch(new URL(path, url)).then(async response => {
    assert.ok(response.ok, `${path}: HTTP ${response.status}`);
    return response.json();
  });
  const [work] = await get('/api/works');
  assert.ok(work?.id, 'generation saves the new work');
  const progress = await get(`/api/image-job?work=${work.id}`);
  assert.equal(progress.phase, 'making');
  assert.equal(progress.job, jobs[0].id);
  assert.equal((await get(`/api/image-job?job=${progress.job}`)).phase, 'making');
  // Reload during generation and pick up the same job without starting another.
  await cdp('Page.reload');
  await until(`document.documentElement.dataset.navigation === "ready" &&
    document.documentElement.dataset.mode === "preview" && !!document.querySelector(".pv-bar")`, 'restored generation', 60000);
  await until(`!!document.querySelector(".pv-file")`, 'restored job finished', 480000);
  assert.equal(await evaluate(`document.querySelector('.pv-file').previousElementSibling.textContent`), '刻录文件已生成');
  const ready = await get(`/api/image-job?work=${work.id}`);
  assert.equal(ready.phase, 'ready');
  const {grating_view: guide} = ready.iso;
  assert.equal(guide.axis, 'x');
  assert.deepEqual(guide.views.map(v => v.angle_deg), [0, 6]);
  const viewing = await evaluate(`(() => {
    const el = document.querySelector('.grating-shoot-guide');
    return {eye: el.querySelector('.grating-guide-eye').textContent,
      lamp: el.querySelector('.grating-guide-lamp').textContent,
      motion: el.querySelector('.grating-guide-motion').textContent,
      order: [...el.querySelectorAll('.grating-guide-order li')].map(item => item.textContent)};
  })()`);
  assert.match(viewing.eye, /眼睛离盘心 224 mm。盘放平。从盘心向 12 点 28 mm 就是眼位。.*高 222 mm。/);
  assert.match(viewing.lamp, /从盘心向 12 点 76 mm 就是灯位。.*高 222 mm。/);
  assert.doesNotMatch(viewing.eye + viewing.lamp, / 0 mm/);
  assert.match(viewing.lamp, /顺时针数 0°/);
  assert.match(viewing.motion, /抬起 12 点/);
  assert.match(viewing.order[0], /第 1 张 · 0°/);
  assert.match(viewing.order[1], /第 2 张 · \+6°/);
  await evaluate(`(() => {
    const guide = document.querySelector('.grating-shoot-guide');
    guide.open = true;
    guide.scrollIntoView({block:'nearest', behavior:'instant'});
  })()`);
  await captureThemes('grating-preview-export');
  const filed = await get(`/api/works/${work.id}`);
  const [record] = filed.discs;
  assert.equal(record.type, 'iso');
  assert.match(record.source_design_asset, /^assets\/[a-f0-9]{64}$/);
  assert.equal(record.source_design_asset, record.design_asset);
  assert.ok(record.iso_path.replaceAll('\\', '/').endsWith('/' + ready.iso.path));
  await evaluate('document.getElementById("next").click()');
  await until(`document.documentElement.dataset.mode === "burn" &&
    !!document.querySelector('.burn-page:not([hidden]) .burn-consent input')`, 'file made, burn page', 60000);
  const done = await fetch(new URL('/api/state', url)).then(r => r.json()).then(s => s.jobs.find(j => j.action === 'gratingcard'));
  assert.equal(done.exit, 0);
  // Back: the export page shows the file it made
  await evaluate('document.getElementById("back").click()');
  await until(`document.documentElement.dataset.mode === "preview" && document.querySelector(".pv-file") &&
    document.documentElement.dataset.navigation === "ready" && location.hash === "#/preview"`, 'back to the export page', 60000);
  assert.match(await evaluate(`document.querySelector(".pv-file b").textContent`), /-grating-.*\.iso$/);
  // and the editor still has the group, its effect and its angles
  await evaluate('document.getElementById("back").click()');
  await until(`document.documentElement.dataset.mode === "design" && document.querySelectorAll('.grp .lay').length === 2`, 'back to the editor', 60000);
  assert.deepEqual(await evaluate(`(async () => ${angles})()`), [0, 6]);
  assert.deepEqual(await evaluate('window.gcErrors'), []);
  // Open the production after-burn page with a stand-in record and the genuine ISO metadata.
  await cdp('Page.navigate', {url: url + '#/lobby'});
  await until(`location.hash === '#/lobby' && document.documentElement.dataset.home === 'lobby' &&
    !document.documentElement.dataset.mode && document.documentElement.dataset.navigation === 'ready'`, 'lobby for saved burn review');
  await evaluate(`(async () => {
    const {setWorksForTest} = await import('./pastworks/works.mjs');
    const afterburn = await import('./afterburn.js');
    const backend = await import('./api.js');
    const id = ${JSON.stringify(work.id)}, iso = ${JSON.stringify(ready.iso.path)};
    setWorksForTest({
      afterBurn: async () => ({name: '光栅角度预览', media: 'dvd',
        record: {burn_id: 'fixture', iso_path: iso, observation: {choice: 'correct'}}}),
      burnThumb: async () => {
        const token = new URLSearchParams(location.search).get('token');
        const response = await fetch('/api/works/' + id + '/thumb', {headers: {'X-Discprobe-Token': token}});
        if (!response.ok) throw Error('Missing work thumbnail');
        return response.blob();
      }
    });
    window.reviewFixture = {afterburn, id, api: {
      backend: {request(path) { window.isoGuideRequest = path; return backend.request(path); }},
      $: id => document.getElementById(id), lang: () => 'zh'
    }};
    await afterburn.open(reviewFixture.api, id);
    const guide = document.querySelector('.after-burn .grating-shoot-guide');
    guide.open = true;
    guide.scrollIntoView({block: 'nearest', behavior: 'instant'});
  })()`);
  assert.equal(await evaluate('window.isoGuideRequest'), '/api/iso?path=' + encodeURIComponent(ready.iso.path));
  await until(`document.documentElement.dataset.mode === 'afterburn' &&
    document.querySelector('.after-burn .grating-shoot-guide[open]')?.getBoundingClientRect().width > 0 &&
    document.querySelector('.after-burn .ab-disc')?.naturalWidth > 0`, 'visible saved burn guide and thumbnail');
  await captureThemes('grating-preview-afterburn');
  await evaluate(`(async () => {
    const {afterburn, id, api} = reviewFixture;
    api.backend.request = () => Promise.reject(Error('Missing ISO'));
    await afterburn.open(api, id);
  })()`);
  assert.ok(await evaluate(`!!document.querySelector('.after-burn .colour-shoot-guide:not(.grating-shoot-guide)')`));
  assert.deepEqual(await evaluate('window.gcErrors'), []);
  console.log('PASS grating layer group: effects and angles, automatic filing, reload during generation, burn page, back');
} catch (error) {
  // what the back end saw: its jobs and the end of its log
  if (server) {
    const state = await fetch(new URL('/api/state', globalThis.labUrl)).then(r => r.json()).catch(() => null);
    console.error('jobs:', JSON.stringify(state?.jobs?.map(j => ({action: j.action, exit: j.exit, args: j.args})) ?? null).slice(0, 3000));
    for (const job of state?.jobs ?? []) {
      const events = await fetch(new URL(`/api/jobs/${job.id}?after=0`, globalThis.labUrl)).then(r => r.json()).catch(() => null);
      console.error('job', job.action, JSON.stringify(events?.events?.slice(-12) ?? events).slice(0, 4000));
    }
    console.error('server log:', globalThis.labLog?.().slice(-4000));
  }
  throw error;
} finally {
  if (server && server.exitCode === null) { const closed = once(server, 'exit'); server.kill(); await closed; }
  await stopBrowser(browser, socket);
  await rm(temp, {recursive: true, force: true, maxRetries: 8, retryDelay: 300});
}
