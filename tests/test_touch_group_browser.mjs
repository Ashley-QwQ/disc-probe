import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const manifest = JSON.parse(await readFile(new URL('../discprobe/web/gui.json', import.meta.url), 'utf8'));
const fixture = await serveBrowserFixture(new Map([['/api/version', ['application/json', JSON.stringify({
  api_version: '1.0', capabilities: [...manifest.required_capabilities, ...manifest.optional_capabilities],
})]]]));
const browserChoice = selectBrowser();
assert.ok(browserChoice.shell);
const directory = await mkdtemp(join(tmpdir(), 'touch-browser-'));
const shots = join(tmpdir(), 'screenshots');
const toggle = '[data-a="select-layers"]';
const group = '.grp-make';
const first = '.lays > .lay:nth-child(1) .nm';
const second = '.lays > .lay:nth-child(2) .nm';
let browser, socket, sequence = 0, touch = false;
const pending = new Map();

function cdp(method, params = {}) {
  const id = ++sequence;
  const result = new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error(`CDP timeout: ${method}`)); }, 20000);
    pending.set(id, message => {
      clearTimeout(timer);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    });
  });
  socket.send(JSON.stringify({id, method, params}));
  return result;
}

async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}

const page = (fn, ...args) => evaluate(`(${fn})(${args.map(value => JSON.stringify(value)).join(',')})`);
const frames = () => evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))');

async function waitFor(probe, description) {
  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    const value = await probe();
    if (value) return value;
    await delay(60);
  }
  throw Error('Timed out waiting for ' + description);
}

async function reveal(selector) {
  await page(selector => document.querySelector(selector).scrollIntoView({block:'center'}), selector);
  await frames();
}

async function press(selector, modifiers = 0) {
  await reveal(selector);
  const hit = await page(selector => {
    const el = document.querySelector(selector), r = el.getBoundingClientRect();
    const x = r.x + r.width / 2, y = r.y + r.height / 2;
    return {x, y, usable: !el.disabled && el.contains(document.elementFromPoint(x, y))};
  }, selector);
  assert.ok(hit.usable, `${selector} is reachable at ${JSON.stringify(hit)}`);
  const {x, y} = hit;
  if (touch) {
    await cdp('Input.dispatchTouchEvent', {type:'touchStart', touchPoints:[{x, y}]});
    await cdp('Input.dispatchTouchEvent', {type:'touchEnd', touchPoints:[]});
  } else {
    const point = {x, y, modifiers, button:'left', clickCount:1};
    await cdp('Input.dispatchMouseEvent', {type:'mousePressed', ...point});
    await cdp('Input.dispatchMouseEvent', {type:'mouseReleased', ...point});
  }
  await frames();
}

async function shot(name) {
  await evaluate('document.fonts.ready');
  await delay(350);
  await frames();
  const {data} = await cdp('Page.captureScreenshot', {format:'png', captureBeyondViewport:false});
  await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
}

async function nodeId(selector) {
  const {root} = await cdp('DOM.getDocument');
  return (await cdp('DOM.querySelector', {nodeId:root.nodeId, selector})).nodeId;
}

async function assertToggle(label, pressed) {
  const {nodes:[ax]} = await cdp('Accessibility.getPartialAXTree', {nodeId:await nodeId(toggle), fetchRelatives:false});
  assert.equal(ax.role.value, 'button');
  assert.equal(ax.name.value, label);
  assert.equal(ax.properties.find(property => property.name === 'pressed').value.value, String(pressed));
  assert.equal(await page(selector => document.querySelector(selector).getAttribute('aria-pressed'), toggle), String(pressed));
}

async function state() {
  return await page(() => ({
    selected:edit.state().selected,
    picked:edit.state().picked.length,
    marked:document.querySelectorAll('.lay.picked[aria-selected="true"]').length,
    aria:document.querySelectorAll('.lay[aria-selected="true"]').length,
    group:!!document.querySelector('.grp-make'),
    bar:document.querySelector('.fbar').hidden,
  }));
}

async function checkPick(selected, picked, group, aria = picked) {
  assert.deepEqual(await state(), {selected, picked, marked:picked, aria, group, bar:true});
}

async function width(w, h) {
  await cdp('Emulation.setDeviceMetricsOverride', {width:w, height:h, deviceScaleFactor:1, mobile:touch});
  await frames();
}

async function open(lang, w, h, mobile) {
  touch = mobile;
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:mobile});
  await cdp('Emulation.setUserAgentOverride', {userAgent:mobile
    ? 'Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Mobile Safari/537.36'
    : (await cdp('Browser.getVersion')).userAgent});
  await width(w, h);
  const path = `/home/index.html?mock&touchLang=${lang}`;
  assert.equal((await cdp('Page.navigate', {url:fixture.origin + path})).errorText, undefined);
  await waitFor(() => evaluate(`location.search.includes('touchLang=${lang}') && document.documentElement?.dataset.navigation === 'ready'`), 'home');
  await page(async lang => {
    const {start, editorActions} = await import('./design.js');
    const item = {kind:'unset', name:'DVD-R', s:'none'};
    start({$:id=>document.getElementById(id), lang:()=>lang, T:()=>({}), reduce:true,
      current:()=>({col:'dvd',item}), focusDisc:()=>null, nextWhy(){}, state:()=>({}),
      backend:{state:async()=>({})}}, {newPlan:true, name:'Sun and moon', fly:false, noDisc:true, batchDeferred:true});
    window.edit = editorActions();
    document.querySelector('.f-img').addEventListener('click', event => event.preventDefault());
  }, lang);
  await waitFor(() => evaluate('getComputedStyle(document.querySelector(".ws")).position === "fixed" && edit.editor.rigData'), 'editor');
  assert.deepEqual(await evaluate('[innerWidth, innerHeight, matchMedia("(pointer: coarse)").matches, /Android/.test(navigator.userAgent)]'), [w, h, mobile, mobile]);
  if (mobile) await press('.ed-panel-picker [data-panel="layers"]');
}

async function importPictures() {
  const paths = [];
  for (const [name, color] of [['Sun', '#e5ada1'], ['Moon', '#8aabcd']]) {
    const data = await page((name, color) => {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 180;
      const g = canvas.getContext('2d');
      g.fillStyle = color;
      g.beginPath(); g.arc(90, 90, 70, 0, Math.PI * 2); g.fill();
      if (name === 'Moon') {
        g.globalCompositeOperation = 'destination-out';
        g.beginPath(); g.arc(120, 62, 67, 0, Math.PI * 2); g.fill();
      }
      return canvas.toDataURL().split(',')[1];
    }, name, color);
    const path = join(directory, name + '.png');
    await writeFile(path, Buffer.from(data, 'base64'));
    paths.push(path);
  }
  await press('.col-l [data-a="import"]');
  await cdp('DOM.setFileInputFiles', {nodeId:await nodeId('.f-img'), files:paths});
  await waitFor(() => evaluate('document.querySelectorAll(".lay").length === 2 && edit.state().selected !== null'), 'two picture layers');
}

async function makeGrating() {
  await press(group);
  assert.equal(await evaluate('document.querySelectorAll(".grp .lay").length'), 2);
  assert.equal(await evaluate('edit.state().picked.length'), 0);
  await press('[data-effect="flip"]');
  assert.deepEqual(await evaluate('edit.state().layers.slice().reverse().map(layer => layer.angle)'), [0, 6]);
}

try {
  await mkdir(shots, {recursive:true});
  browser = launchBrowser(browserChoice, join(directory, 'profile'), ['--disable-component-update', '--mute-audio', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
    {disableGpu:true, stdio:'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).match(/^\d+/)?.[0], 'DevTools port');
  const tabs = await fetch(`http://127.0.0.1:${port}/json/list`).then(response => response.json());
  socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data);
    if (message.method === 'Page.javascriptDialogOpening' && message.params.type === 'beforeunload') {
      void cdp('Page.handleJavaScriptDialog', {accept:true});
      return;
    }
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  };
  await cdp('Page.enable');
  await cdp('DOM.enable');
  await cdp('Accessibility.enable');
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    if (location.origin === ${JSON.stringify(fixture.origin)}) {
      localStorage.setItem('dp-lang', new URLSearchParams(location.search).get('touchLang'));
      localStorage.setItem('dp-theme', 'light');
      localStorage.setItem('dp-motion', 'off');
      window.touchErrors = [];
      addEventListener('error', event => touchErrors.push(event.message));
      addEventListener('unhandledrejection', event => touchErrors.push(String(event.reason)));
    }
  `});

  for (const [lang, label] of [['zh', '多选'], ['en', 'Select']]) {
    await open(lang, 390, 844, true);
    await importPictures();
    await press('.ed-panel-picker [data-panel="layers"]');
    await press('[data-ed-tool="pan"]');
    await press('.ed-panel-picker [data-panel="layers"]');
    const selected = await evaluate('edit.state().selected');
    await assertToggle(label, false);
    await press(toggle);
    await assertToggle(label, true);
    await checkPick(selected, 0, false);
    await press(first); await checkPick(selected, 1, false);
    await delay(400);
    await press(first); await checkPick(selected, 0, false);
    await delay(400);
    await press(second); await checkPick(selected, 1, false);
    await press(toggle);
    await assertToggle(label, false);
    await checkPick(selected, 0, false, 1);
    await press(toggle);
    await press(first); await checkPick(selected, 1, false);
    await press(second); await checkPick(selected, 2, true);
    await shot(`${lang}-390x844-picking`);
    await makeGrating();
    await shot(`${lang}-390x844-grating`);
    await press('.ed-panel-picker [data-panel="layers"]');
    await assertToggle(label, false);
    assert.deepEqual(await evaluate('touchErrors'), []);
    console.log(`PASS ${lang} 390x844 touch import, toggle, deselect, clear, group, angles, AX state`);
  }

  await open('zh', 1440, 900, false);
  const toggleHidden = () => page(selector => document.querySelector(selector).hidden, toggle);
  assert.ok(await toggleHidden());
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:true});
  await waitFor(async () => !await toggleHidden(), 'wide coarse pointer');
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:false});
  await waitFor(toggleHidden, 'wide fine pointer');
  await width(850, 900);
  await assertToggle('多选', false);
  await importPictures();
  await press(toggle); await press(first);
  assert.equal(await evaluate('edit.state().picked.length'), 1);
  await width(851, 900);
  await waitFor(toggleHidden, '851 px fine pointer');
  assert.equal(await evaluate('edit.state().picked.length'), 0);
  await width(1440, 900);
  await press(first); await press(second, 8);
  assert.equal(await evaluate('document.querySelectorAll(".lay.picked").length'), 2);
  await press(first); await press(second, 2);
  assert.equal(await evaluate('document.querySelectorAll(".lay.picked").length'), 2);
  assert.equal(await page(selector => document.querySelector(selector).textContent, group), '编组（Ctrl+G）');
  await makeGrating();
  assert.ok(await toggleHidden());
  await shot('zh-1440x900-grating');
  assert.deepEqual(await evaluate('touchErrors'), []);
  console.log('PASS zh 1440x900 fine pointer hidden, Ctrl and Shift grouping, wide coarse pointer, 850/851 px breakpoint');
} finally {
  await stopBrowser(browser, socket);
  await fixture.close();
  removeProfile(directory, tmpdir());
}
