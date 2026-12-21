// Drive the shipped editor on the mock home page, without a disc or core.
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const output = process.env.EDITOR_EN_SHOTS;
const audit = process.env.EDITOR_EN_AUDIT === '1';
const selected = selectBrowser();
assert.ok(selected.shell, 'This test requires chrome-headless-shell');
const manifest = JSON.parse(await readFile(new URL('../discprobe/web/gui.json', import.meta.url), 'utf8'));
const json = data => ['application/json', JSON.stringify(data)];
const routes = new Map([
  ['/api/version', json({
    api_version: '1.0', capabilities: [...manifest.required_capabilities, ...manifest.optional_capabilities],
  })],
  ['/api/files-layout', json({
    folder: 'C:/sample-files', file_count: 2, file_bytes: 1712, file_sectors: 2, metadata_sectors: 32,
    occupied_radius_mm: [[24, 25]], picture_radius_mm: [[25, 58]],
    radius_source: 'nominal', review: 'sample-review',
    files: [{path:'notes.txt', bytes:512}, {path:'very-long-disc-file-name-for-the-editor-wrap-check.txt', bytes:1200}],
  })],
  ['/api/files-authorize', json({token: 'sample-token'})],
  ['/api/template', ['application/zip', 'small fixture download']],
]);
const fixture = await serveBrowserFixture(routes);
let browser, socket, directory, sequence = 0, checks = 0, actions = 0;
let label, width, phone, lang;
const pending = new Map(), problems = [], evidence = {};

async function waitFor(probe, description) {
  const until = Date.now() + 20000;
  while (Date.now() < until) {
    const value = await probe();
    if (value) return value;
    await delay(50);
  }
  throw Error('Timed out waiting for ' + description);
}

function cdp(method, params = {}) {
  const id = ++sequence;
  const reply = new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(Error(method)); }, 20000);
    pending.set(id, message => {
      clearTimeout(timer);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    });
  });
  socket.send(JSON.stringify({id, method, params}));
  return reply;
}

async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}

const ready = expression => waitFor(() => evaluate(expression), expression);
const frames = () => evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))');
const pageCall = (fn, ...args) => evaluate(`(${fn})(${args.map(value => JSON.stringify(value)).join(',')})`);

async function reveal(selector, block = 'center') {
  assert.ok(await pageCall(selector => !!document.querySelector(selector), selector), selector);
  await pageCall((selector, block) => document.querySelector(selector).scrollIntoView({block}), selector, block);
  await frames();
}

async function press(selector, modifiers = 0) {
  await reveal(selector);
  const hit = await pageCall(selector => {
    const el = document.querySelector(selector), r = el.getBoundingClientRect();
    const x = r.x + r.width / 2, y = r.y + r.height / 2;
    const target = document.elementFromPoint(x, y);
    return {x, y, target:target?.outerHTML.slice(0, 160), disabled:!!el.disabled,
      usable:r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth &&
      r.top >= 0 && r.bottom <= innerHeight && !el.disabled && el.getAttribute('aria-disabled') !== 'true' &&
      el.contains(target)};
  }, selector);
  actions++;
  if (!hit.usable) {
    problems.push(`${label}: cannot reach ${selector} (${JSON.stringify(hit)})`);
    if (audit) await pageCall((selector, modifiers) => document.querySelector(selector).dispatchEvent(
      new MouseEvent('click', {bubbles:true, ctrlKey:modifiers === 2, shiftKey:modifiers === 8})), selector, modifiers);
    return;
  }
  if (phone && !modifiers) {
    await cdp('Input.dispatchTouchEvent', {type:'touchStart', touchPoints:[{x:hit.x,y:hit.y}]});
    await cdp('Input.dispatchTouchEvent', {type:'touchEnd', touchPoints:[]});
  } else {
    const point = {x:hit.x,y:hit.y,button:'left',clickCount:1,modifiers};
    await cdp('Input.dispatchMouseEvent', {type:'mousePressed', ...point});
    await cdp('Input.dispatchMouseEvent', {type:'mouseReleased', ...point});
  }
  await frames();
}

async function enter(selector, value) {
  await pageCall((selector, value) => {
    const input = document.querySelector(selector);
    input.value = value;
    input.dispatchEvent(new Event(input.tagName === 'SELECT' ? 'change' : 'input', {bubbles:true}));
  }, selector, value);
  await frames();
}

async function state(name, anchor) {
  if (anchor) await reveal(anchor);
  await frames();
  const result = await pageCall(() => {
    const cjk = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Script=Bopomofo}]/u;
    const visible = node => !node.closest('[hidden], .toast:not(.on), script, style') &&
      node.checkVisibility({checkOpacity:true, checkVisibilityCSS:true});
    const layer = text => text.replaceAll('自带图片', '');
    const text = new Set();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode, parent = node.parentElement;
      if (parent.closest('#lang') && node.data.trim() === '中文') continue;
      if (parent.closest('.ed-float-tip[hidden]')) continue;
      if (parent.closest('svg title') || !visible(parent) || !cjk.test(layer(node.data))) continue;
      const range = new Range();
      range.selectNodeContents(node);
      if (range.getClientRects().length) text.add(node.data.trim());
    }
    for (const node of document.querySelectorAll('.ws [placeholder], .ws [title], .ws [aria-label], .ws svg title')) {
      if (!visible(node.closest('svg') ?? node)) continue;
      for (const value of [node.placeholder, node.getAttribute('title'), node.getAttribute('aria-label'),
        node.matches('title') ? node.textContent : null]) {
        if (value && cjk.test(layer(value))) text.add(value);
      }
    }
    const overflow = [...document.querySelectorAll('.ws .col, .ws .ed-material-scroll, .ws .ed-options, .ws .fbar, .ws .grating-tabs, .ws .ed-fill-choice, .ws .viewsw')]
      .filter(el => visible(el) && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1)
      .map(el => [el.className, el.scrollWidth, el.clientWidth]);
    return {viewport:innerWidth, scroll:document.scrollingElement.scrollWidth, text:[...text], overflow};
  });
  const key = `${label}-${name}`;
  evidence[key] = result;
  if (lang === 'en') {
    checks++;
    if (result.viewport !== width || result.scroll !== width || result.text.length || result.overflow.length)
      problems.push(`${key}: ${JSON.stringify(result)}`);
  }
  if (output) {
    const {data} = await cdp('Page.captureScreenshot', {format:'png'});
    await writeFile(join(output, key + '.png'), Buffer.from(data, 'base64'));
  }
}

const picker = panel => `.ed-panel-picker [data-panel="${panel}"]`;
const tab = name => `[data-ed-tab="${name}"]`;
const picture = '#ed-colour-picture-panel ';
const manual = '#ed-colour-panel ';
const mobilePanel = panel => phone ? press(picker(panel)) : Promise.resolve();

async function openEditor(w, h, language) {
  width = w; phone = w === 390; lang = language; label = `${lang}-${w}x${h}`;
  await cdp('Emulation.setDeviceMetricsOverride', {width:w, height:h, deviceScaleFactor:1, mobile:phone});
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:phone});
  const path = '/home/index.html?mock&editorLang=' + lang + '&width=' + w;
  const url = fixture.origin + path;
  assert.equal((await cdp('Page.navigate', {url})).errorText, undefined);
  await ready(`location.pathname + location.search === ${JSON.stringify(path)} &&
    document.documentElement?.dataset.navigation === 'ready'`);
  await evaluate(`(async () => {
    const {start, editorActions} = await import('./design.js');
    const item = {kind:'unset', name:'DVD-R', s:'none'};
    start({$:id=>document.getElementById(id), lang:()=> '${lang}', T:()=>({}), reduce:true,
      current:()=>({col:'dvd',item}), focusDisc:()=>null, nextWhy(){}, state:()=>({}),
      backend:{state:async()=>({})}},
      {newPlan:true, name:'Sample work', fly:false, noDisc:true, batchDeferred:true});
    window.edit = editorActions();
    const art = document.createElement('canvas'); art.width = art.height = 120;
    const g = art.getContext('2d'), grad = g.createLinearGradient(0,0,120,120);
    grad.addColorStop(0,'#22365b'); grad.addColorStop(1,'#d28053');
    g.fillStyle = grad; g.fillRect(0,0,120,120);
    g.fillStyle = '#f4e8c8'; g.beginPath(); g.arc(60,60,29,0,2*Math.PI); g.fill();
    const png = await new Promise(resolve=>art.toBlob(resolve));
    window.picturePng = png;
    window.pickPicture = name => {
      const transfer = new DataTransfer();
      transfer.items.add(new File([png],name,{type:'image/png'}));
      const input = document.querySelector('.f-img');
      input.files = transfer.files; input.dispatchEvent(new Event('change'));
    };
    document.querySelector('.f-img').addEventListener('click', e=>e.preventDefault());
    window.showSaveFilePicker = async () => ({
      name:'Sample work.discdesign', createWritable:async()=>({write:text=>window.savedWork=text,close(){}}),
    });
    window.showOpenFilePicker = async () => [{getFile:async()=>new File(
      [window.fileToOpen ?? window.savedWork], 'Sample work.discdesign', {type:'application/json'})}];
    await document.fonts.ready;
  })()`);
  await ready('getComputedStyle(document.querySelector(".ws")).position === "fixed" && edit.editor.rigData');
}

// Short of room: one row in the bar, every tool in sight, and the empty state clear of the notes (review 10).
async function tight(w, h, language) {
  await openEditor(w, h, language);
  const gap = await evaluate(`(() => {
    const notes = [...document.querySelectorAll('.ed-view-note > p')].filter(p => p.offsetParent && p.textContent.trim());
    return Math.min(...notes.map(p => p.getBoundingClientRect().top)) - document.querySelector('.empty-c .row').getBoundingClientRect().bottom;
  })()`);
  assert.ok(gap >= 12, `${label}: the empty state's buttons are ${gap}px above the notes`);
  await evaluate('pickPicture("picture.png")');
  await ready('edit.state().layers.length === 1 && !document.querySelector(".fbar").hidden');
  await state('bar');
  const bar = await evaluate(`(() => {
    const b = document.querySelector('.fbar'), r = b.getBoundingClientRect(), t = document.querySelector('.tools-v'), cv = document.querySelector('.cv').getBoundingClientRect();
    return {compact: b.hasAttribute('data-compact'), over: b.scrollWidth - b.clientWidth, below: r.bottom - cv.top, right: cv.right - r.right,
      tools: t.scrollHeight - t.clientHeight, shortest: Math.min(...[...t.querySelectorAll('.tb')].map(x => x.offsetHeight)),
      fields: [...b.querySelectorAll(':scope > label input')].map(i => i.dataset.k).join(), rest: getComputedStyle(b.querySelector('.fb-rest')).display};
  })()`);
  assert.deepEqual({compact: bar.compact, over: bar.over, tools: bar.tools, fields: bar.fields, rest: bar.rest},
    {compact: true, over: 0, tools: 0, fields: 'x,y,width,rot', rest: 'none'}, label);
  assert.ok(bar.below <= 66 && bar.right >= 0 && bar.shortest >= 32, `${label}: ${JSON.stringify(bar)}`);
  // keyboard: Enter opens it, Tab goes into it, the same layer keeps it open over a lock, Esc closes and gives focus back
  const key = async (name, code, text) => {
    await cdp('Input.dispatchKeyEvent', {type:'keyDown', key:name, code:name, windowsVirtualKeyCode:code, ...(text ? {text} : {})});
    await cdp('Input.dispatchKeyEvent', {type:'keyUp', key:name, code:name, windowsVirtualKeyCode:code});
    await frames();
  };
  const at = () => evaluate(`(() => { const b = document.querySelector('.fbar'), a = document.activeElement;
    return [b.querySelector('.fb-more').getAttribute('aria-expanded'), getComputedStyle(b.querySelector('.fb-rest')).display, a.dataset.a ?? a.dataset.k ?? ''].join(); })()`);
  await evaluate(`document.querySelector('.fb-more').focus()`);
  await key('Enter', 13, '\r'); assert.equal(await at(), 'true,grid,more', label);
  await key('Tab', 9); assert.equal(await at(), 'true,grid,opacity', label);
  await key('Tab', 9); assert.equal(await at(), 'true,grid,lock', label);
  await key('Enter', 13, '\r'); assert.equal(await at(), 'true,grid,lock', label + ': lock');
  assert.equal(await evaluate('edit.state().layers[0].locked'), true);
  await key('Enter', 13, '\r');
  await key('Escape', 27); assert.equal(await at(), 'false,none,more', label + ': Esc');
  assert.equal(await evaluate('document.documentElement.dataset.mode'), 'design', 'Esc only closes the actions');
  assert.equal(await evaluate(`document.querySelector('.fbar [data-a="del"] .fb-word').textContent`), language === 'en' ? 'Delete' : '删除');
  checks++;
}

async function walkthrough(w, h, language) {
  routes.delete('/api/editor-colour-palette');
  await openEditor(w, h, language);
  await state('01-empty');
  await press('.empty-c [data-a="import"]');
  await evaluate('pickPicture("自带图片.png")');
  await ready('edit.state().layers.length === 1');
  await state('02-import-and-properties');
  if (await evaluate(`document.querySelector('.fbar').hasAttribute('data-compact')`)) await press('.fbar [data-a="more"]');
  await press('.fbar [data-ed-tone-fill="dark"]');
  const undo = await pageCall(() => {
    const r = document.querySelector('[data-history="undo"]').getBoundingClientRect();
    return {x:r.x+r.width/2,y:r.y+r.height/2};
  });
  await cdp('Input.dispatchMouseEvent', {type:'mouseMoved', ...undo});
  await state('03-undo');
  if (lang === 'en' && !audit) {
    const tipLayout = await pageCall(() => {
      // the hint is one layer outside the (possibly scrolling) rail: whole in the window, beside the button
      const tip = document.querySelector('.ed-float-tip'), undo = document.querySelector('[data-history="undo"]');
      const box = tip?.getBoundingClientRect(), b = undo.getBoundingClientRect();
      return {shown: !!tip && !tip.hidden && tip.textContent.includes('Undo'), left: box?.left, right: box?.right, edge: innerWidth, button: b.right,
        described: undo.getAttribute('aria-describedby') === tip?.id};
    });
    assert.ok(tipLayout.shown && tipLayout.described && tipLayout.left >= tipLayout.button && tipLayout.right <= tipLayout.edge,
      `Undo hint fits beside the tools: ${JSON.stringify(tipLayout)}`);
  }
  await press('[data-history="undo"]');
  await ready('edit.state().assignments.length === 0');
  await press('[data-ed-tool="rectangle"]');
  await evaluate('edit.editor.select({tool:"rectangle",a:[23,10],b:[39,26]})');
  await state('04-selection');
  await press('.ed-options [data-ed-tone-fill="light"]');
  await press('.ed-options [data-ed-tone-fill="dark"]');
  await ready('edit.state().assignments.length === 2');
  await press('.ed-options [data-ed-action="clear"]');
  await press('[data-ed-tool="sector"]');
  await state('05-sector');
  await press('[data-ed-tool="move"]');
  await mobilePanel('layers');
  await press('.col-l [data-a="import"]');
  await evaluate('pickPicture("Second picture.png")');
  await ready('edit.state().layers.length === 2');
  await press('.lay:nth-child(1) .nm');
  await press('.lay:nth-child(2) .nm', 2);
  await state('06-layers', '.grp-make');
  await press('.grp-make');
  await state('07-grating', '.grating-effects');
  await press('[data-effect="flip"]');
  await enter('[data-grating-angle]', '-4.5');
  await state('08-grating-tilt', '[data-grating-angle]');
  await mobilePanel('layers');
  await press('[data-g="ungroup"]');
  await press('.lay:nth-child(1) [data-a="more"]');
  await state('09-layer-actions', '.lay:nth-child(1)');
  await press('.lay:nth-child(1) [data-a="more"]');
  await press('.template-options > summary');
  await enter('[data-template-grid]', '5');
  await state('10-template', '.template-picker');
  await press('[data-a="template"]');
  await ready('document.querySelector(".toast.on[data-error-toast]")');
  await press('.toast.on .dp-error-detail > summary');
  await state('11-template-no-batch');
  await press('.toast.on[data-error-toast] > button');
  await ready('!document.querySelector(".toast.on")');
  await evaluate('edit.state().item.geo = "sample-geometry.json"');
  await press('[data-a="template"]');
  await ready('document.querySelector(\'[data-a="template"]\').disabled === false');
  await press('.disc-files-step details summary');
  await state('12-files', '.disc-files-step [data-files="folder"]');
  await enter('[data-files="folder"]', 'C:/sample-files');
  await enter('[data-files="margin"]', '1');
  await press('[data-files="check"]');
  await state('13-files-error', '[data-files="status"]');
  await enter('[data-files="margin"]', '0.05');
  await press('[data-files="check"]');
  await ready('!document.querySelector(\'[data-files="review"]\').hidden');
  await state('14-files-review', '[data-files="confirm"]');
  await press('[data-files="confirm"]');
  await ready('edit.state().files.token === "sample-token"');
  await state('15-files-confirmed', '[data-files="status"]');
  await press('.filebtns [data-a="save"]', 8);
  await ready('window.savedWork && !edit.state().dirty');
  await state('16-save-work');
  await evaluate('window.fileToOpen = "{}"');
  await press('.filebtns [data-a="open"]');
  await ready('document.querySelector(".toast.on")?.textContent.includes("Sample work.discdesign")');
  await state('17-open-error');
  await evaluate('delete window.fileToOpen');
  await press('.filebtns [data-a="open"]');
  await ready('edit.state().selected === null && edit.state().layers.length === 2 && !edit.state().dirty');
  assert.equal(await evaluate('edit.editor.panelState().tab'), 'tone', 'an opened black-and-white work starts on Tone');
  await state('18-open-work');
  await press('.lay:nth-child(1) .nm');
  await mobilePanel('tone');
  await press(tab('tone'));
  await enter('[data-tone="brightness"]', '25');
  await press('[data-ed-action="tone-reset"]');
  await press('#ed-tone-panel summary');
  await state('19-tone', '#ed-tone-panel summary');
  await press(tab('colour-picture'));
  assert.ok(await evaluate(`(() => {
    const panel = document.querySelector('#ed-colour-picture-panel');
    const intro = panel.querySelector('.ed-colour-intro');
    const preview = panel.querySelector('[data-ed-colour-preview]');
    return !intro.open && !!(preview.compareDocumentPosition(intro) & Node.DOCUMENT_POSITION_FOLLOWING);
  })()`), 'the collapsed tutorial follows the preview controls');
  await press(picture + '.ed-colour-intro > summary');
  await ready('edit.editor.panelState().colourIntroOpen === true');
  await evaluate('edit.editor.right()');
  await ready('document.querySelector(".ed-colour-intro").open');
  await state('20-colour-intro', picture + '.ed-colour-intro');
  await press(picture + '[data-ed-dismiss-colour-intro]');
  await ready('!document.querySelector(".ed-colour-intro").open');
  await enter(picture + '[data-ed-offset="0"]', '0');
  await enter(picture + '[data-ed-offset="1"]', '0');
  await press(picture + '.ed-rig-offset button');
  await state('21-offset-error', picture + '[data-ed-offset-error]');
  await press(picture + '.ed-rig-step .ed-help summary');
  await press(picture + '[data-ed-rig="phone"][data-value="iphone17pro"]');
  await state('22-colour-height', picture + '.ed-rig-heights');
  await press(picture + '[data-ed-rig="height"][data-value="21"]');
  await ready('edit.editor.rigOpen()');
  await state('23-colour-preview', picture + '[data-ed-colour-preview]');
  await press(picture + '.colour-shoot-guide > summary');
  await state('24-shooting-guide', picture + '.colour-shoot-guide > summary');
  await press(tab('colour'));
  await state('25-manual-colour', manual + '.ed-rig-summary');
  await press(manual + '[data-ed-action="rig-change"]');
  await press(manual + '[data-ed-choice="target"][data-value="layer"]');
  await state('26-manual-setup', manual + '.ed-rig-phones');
  await press(manual + '[data-ed-action="rig-change"]');
  await press(manual + '.ed-all summary');
  await press(manual + '.ed-all [data-ed-material="background"]');
  await press(manual + '.ed-material-detail summary');
  await state('27-swatches', manual + '.ed-material-detail summary');
  await press(manual + '[data-ed-choice="fillKind"][data-value="pattern"]');
  await state('28-pattern', manual + '.ed-pattern-options');
  await enter(manual + '[data-ed="pitch_mm"]', '-1');
  await press(manual + '[data-ed-action="fill"]');
  await ready('document.querySelector(\'[data-fill-error="pitch_mm"]\').textContent');
  await state('29-pattern-error', manual + '.ed-pattern-options');
  await press(manual + '[data-ed-choice="fillKind"][data-value="effect"]');
  await state('30-effect', manual + '.ed-effect-options');
  await press(manual + '[data-ed-action="fill"]');
  await ready('edit.state().assignments.some(assignment => assignment.effect)');
  await mobilePanel('tone');
  await press('[data-v="burn"]');
  await state('31-as-burned');
  await press('[data-v="lamp"]');
  await ready('document.querySelector(".lampctl:not([hidden])")');
  await state('32-lamp');
  if (lang === 'en' && !audit) {
    await press('.lampctl [data-c="rotate"]');
    await press('.lampctl [data-c="height"]');
  }
  await press('[data-v="proj"]');
  await state('33-design');

  const materials = await evaluate('edit.state().materials.slice(0,2)');
  routes.set('/api/editor-colour-palette', json({
    materials,
    table: {signature:'fixture',fitted:false,mapping:'relative'},
  }));
  const png = await evaluate('picturePng.arrayBuffer().then(bytes => Array.from(new Uint8Array(bytes)))');
  routes.set('/api/editor-preview', ['image/png', Buffer.from(png)]);
  await mobilePanel('colour-picture');
  if (!phone) await press(tab('colour-picture'));
  await ready('!document.querySelector("[data-ed-colour-preview]").disabled');
  await state('34-colour-preview-ready', picture + '[data-ed-colour-preview]');
  await press(picture + '[data-ed-colour-preview]');
  await ready('edit.state().assignments.some(assignment => assignment.colour)');
  await ready('edit.state().view === "lamp" && edit.editor.colourRenderer?.phase === "ready"');
  await state('35-colour-prediction');
  await press('[data-colour-compare]');
  await ready('document.querySelector("[data-colour-compare]").getAttribute("aria-pressed") === "true"');
  await state('36-colour-compare');
}

try {
  if (output) await mkdir(output, {recursive:true});
  directory = await mkdtemp(join(tmpdir(), 'editor-en-'));
  browser = launchBrowser(selected, join(directory,'profile'), ['--mute-audio','--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1',
    '--remote-debugging-port=0','about:blank'], {disableGpu:true,stdio:'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(()=>'')).match(/^\d+/)?.[0],
    'the DevTools port');
  const tabs = await fetch('http://127.0.0.1:' + port + '/json/list').then(r=>r.json());
  socket = new WebSocket(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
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
  await cdp('Browser.setDownloadBehavior', {behavior:'allow',downloadPath:directory});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    if (location.origin === ${JSON.stringify(fixture.origin)}) {
      localStorage.setItem('dp-lang',new URLSearchParams(location.search).get('editorLang'));
      localStorage.setItem('dp-theme','light');
      localStorage.setItem('dp-motion','off');
      localStorage.setItem('dp-sound','off');
    }
  `});
  await walkthrough(1440, 900, 'en');
  await walkthrough(390, 844, 'en');
  for (const [w, h] of [[1024, 640], [1280, 720], [390, 844]]) for (const language of ['en', 'zh']) await tight(w, h, language);
  if (output) await walkthrough(1440, 900, 'zh');
  if (audit) console.log(problems.join('\n'));
  else assert.deepEqual(problems, []);
  console.log(`${audit ? 'AUDIT' : 'PASS'} ${checks} English states, ${actions} control activations, ${problems.length} findings`);
} finally {
  if (output) await writeFile(join(output, 'layout.json'), JSON.stringify({problems,evidence},null,2));
  await stopBrowser(browser, socket);
  await fixture.close();
  if (directory) removeProfile(directory, tmpdir());
}
