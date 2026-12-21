// Exercise the shipped pages at phone width. The export and burn callbacks only record activation.
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdtemp, readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const chosen = selectBrowser();
assert.ok(chosen.shell, 'This test requires chrome-headless-shell');
const manifest = JSON.parse(await readFile(new URL('../discprobe/web/gui.json', import.meta.url), 'utf8'));
const fixture = await serveBrowserFixture(new Map([['/api/version', ['application/json', JSON.stringify({
  api_version: '1.0', capabilities: [...manifest.required_capabilities, ...manifest.optional_capabilities],
})]]]));
let browser, socket, directory, sequence = 0;
const pending = new Map();

async function waitFor(probe, description) {
  const until = Date.now() + 20000;
  while (Date.now() < until) {
    const result = await probe();
    if (result) return result;
    await delay(50);
  }
  throw Error('Timed out waiting for ' + description);
}

function cdp(method, params = {}) {
  const id = ++sequence;
  const reply = new Promise((resolve, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(Error(method)); }, 20000);
    pending.set(id, message => {
      clearTimeout(timeout);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    });
  });
  socket.send(JSON.stringify({id, method, params}));
  return reply;
}

async function evaluate(expression) {
  const reply = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  assert.ok(!reply.exceptionDetails, reply.exceptionDetails?.exception?.description);
  return reply.result.value;
}

const ready = expression => waitFor(() => evaluate(expression), expression);
const mode = name => ready(`document.documentElement.dataset.mode === ${JSON.stringify(name)}`);

async function primary(page, selector) {
  await evaluate('document.fonts.ready');
  const result = await evaluate(`(() => {
    const button = document.querySelector(${JSON.stringify(selector)});
    const {left,right,top,bottom,width,height} = button.getBoundingClientRect();
    const x = left + width / 2, y = top + height / 2;
    // The language button names its destination in that language. Exempt only that label.
    const toggleLabel = document.querySelector('#lang > span').firstChild;
    const cjk = /[\\p{Script=Han}\\p{Script=Hiragana}\\p{Script=Katakana}\\p{Script=Hangul}\\p{Script=Bopomofo}]/u;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nonEnglish = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node === toggleLabel && node.data === '\u4e2d\u6587') continue;
      if (cjk.test(node.data) && !node.parentElement.closest('script, style') &&
          node.parentElement.checkVisibility({checkOpacity:true, checkVisibilityCSS:true})) {
        nonEnglish.push(node.data.trim());
      }
    }
    return {x,y,nonEnglish,scroll:document.scrollingElement.scrollWidth,viewport:innerWidth,
      fits:width>0 && height>0 && left>=0 && top>=0 && right<=innerWidth && bottom<=innerHeight,
      hit:button.contains(document.elementFromPoint(x,y)),
      enabled:!button.disabled && button.getAttribute('aria-disabled')!=='true',
      clipped:button.scrollWidth>button.clientWidth+1};
  })()`);
  assert.equal(result.viewport, 390, page);
  assert.equal(result.scroll, result.viewport, page + ' scrolls sideways');
  assert.deepEqual(result.nonEnglish, [], page + ' shows untranslated text');
  assert.ok(result.fits && result.hit && result.enabled && !result.clipped, page + ': ' + JSON.stringify(result));
  return result;
}

async function touch(x, y) {
  await cdp('Input.dispatchTouchEvent', {type:'touchStart', touchPoints:[{x,y}]});
  await cdp('Input.dispatchTouchEvent', {type:'touchEnd', touchPoints:[]});
}

async function openHome(scenario) {
  const url = fixture.origin + '/home/index.html?mock&scenario=' + scenario;
  assert.equal((await cdp('Page.navigate', {url})).errorText, undefined);
  await ready(`location.href.startsWith(${JSON.stringify(url)}) &&
    document.documentElement?.dataset.navigation === 'ready' && document.querySelector('#next')?.disabled === false`);
}

try {
  directory = await mkdtemp(join(tmpdir(), 'narrow-en-'));
  browser = launchBrowser(chosen, join(directory,'profile'), ['--mute-audio','--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1',
    '--remote-debugging-port=0','about:blank'], {disableGpu:true,stdio:'ignore'});
  const port = await waitFor(async () => (await readFile(devToolsPortFile(browser), 'utf8').catch(()=>'')).match(/^\d+/)?.[0],
    'the DevTools port');
  const tabs = await fetch('http://127.0.0.1:' + port + '/json/list').then(r=>r.json());
  socket = new WebSocket(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  };
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', {width:390,height:844,deviceScaleFactor:1,mobile:true});
  await cdp('Emulation.setTouchEmulationEnabled', {enabled:true});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source:`
    if (location.origin === ${JSON.stringify(fixture.origin)}) {
      localStorage.setItem('dp-lang','en');
      localStorage.setItem('dp-theme','light');
      localStorage.setItem('dp-motion','off');
      localStorage.setItem('dp-sound','off');
    }
  `});

  await openHome('lobby');
  const lobby = await primary('lobby', '#next');
  await primary('lobby settings', '#settings');
  await touch(lobby.x, lobby.y);
  await mode('newplan');

  await openHome('export');
  await evaluate(`(async () => {
    const {start} = await import('./preview.js');
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = 128;
    start({$:id=>document.getElementById(id),lang:()=> 'en',reduce:true}, {
      media:'dvd', item:{name:'RITEKF1 DVD-R'}, project:{name:'Sample work',render:()=>canvas},
      alongTrackMeasured:true, checks:()=>({geo:'batch',geoName:'RITEKF1 DVD-R',inRange:true}),
      exportIso(){ window.exportActivated=true; return new Promise(()=>{}); }
    });
    document.querySelector('.pv [data-v="design"]').click();
  })()`);
  await mode('preview');
  const preview = await primary('export', '#next');
  await touch(preview.x, preview.y);
  await ready('window.exportActivated === true');

  await openHome('burn');
  await evaluate(`(async () => {
    const {start} = await import('./burn.js');
    start({$:id=>document.getElementById(id),lang:()=> 'en',reduce:true,cam:document.querySelector('.cam'),
      burnerLayer:document.querySelector('.layer.burner'),meta:await fetch('rows.json').then(r=>r.json()),
      placeDisc(){},setTray(){}}, {
      media:'dvd', item:{name:'RITEKF1 DVD-R'}, iso:{path:'iso/sample.iso',bytes:8192000,sectors:4000},
      drive:{id:'X:',name:'Disc Lab',speeds:[4,8]}, discIn:true, swap(){},
      burn(progress){ window.burnActivated=true; progress({progress:.48,elapsed:74,remaining:80}); return {cancel(){}}; }
    });
  })()`);
  await mode('burn');
  await ready('getComputedStyle(document.querySelector(".burn-page")).position === "fixed"');
  await evaluate('document.querySelector(".burn-consent input").scrollIntoView({block:"center"})');
  const consent = await primary('burn consent', '.burn-consent input');
  await touch(consent.x, consent.y);
  await ready('document.querySelector(".burn-consent input").checked');
  const knob = await primary('burn', '.next-confirm .kit-slide-knob');
  const end = await evaluate('document.querySelector(".kit-slide-track").getBoundingClientRect().right - 1');
  await cdp('Input.dispatchTouchEvent', {type:'touchStart', touchPoints:[{x:knob.x,y:knob.y}]});
  await cdp('Input.dispatchTouchEvent', {type:'touchMove', touchPoints:[{x:end,y:knob.y}]});
  await cdp('Input.dispatchTouchEvent', {type:'touchEnd', touchPoints:[]});
  await ready('window.burnActivated === true');
  console.log('PASS 3 English phone-width pages with reachable primary actions');
} finally {
  await stopBrowser(browser, socket);
  await fixture.close();
  if (directory) removeProfile(directory, tmpdir());
}
