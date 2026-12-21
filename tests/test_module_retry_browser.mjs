import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdtemp, readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPort, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const chosen = selectBrowser();
assert.ok(chosen.shell, 'This test requires chrome-headless-shell');
const manifest = JSON.parse(await readFile(new URL('../discprobe/web/gui.json', import.meta.url), 'utf8'));
const fixture = await serveBrowserFixture(new Map([['/api/version', ['application/json', JSON.stringify({
  api_version: '1.0', capabilities: [...manifest.required_capabilities, ...manifest.optional_capabilities],
})]]]));
const dir = await mkdtemp(join(tmpdir(), 'module-retry-'));
let browser, socket, sequence = 0, target, failCount, interceptError;
const pending = new Map(), requests = [];

function cdp(method, params = {}) {
  const id = ++sequence;
  const reply = new Promise((resolve, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(Error(method)); }, 15000);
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
  const result = await cdp('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}

async function waitFor(expression) {
  const deadline = Date.now() + 20000;
  do {
    if (interceptError) throw interceptError;
    if (await evaluate(expression)) return;
    await delay(50);
  } while (Date.now() < deadline);
  throw Error('Timed out waiting for ' + expression);
}

const next = () => evaluate('document.querySelector("#next").click()');
const mode = name => waitFor(`document.documentElement.dataset.mode === '${name}'`);
const notice = 'document.querySelector("#module-load-notice")';

async function exercise(lang, failures, module = 'design.js') {
  requests.length = 0;
  failCount = failures;
  target = '/home/' + module;
  const url = fixture.origin + '/home/index.html?mock&scenario=lobby&retryLang=' + lang + '&fails=' + failures + '&module=' + module;
  await cdp('Page.navigate', {url});
  await waitFor(`location.href.startsWith(${JSON.stringify(url)}) &&
    document.documentElement?.dataset.navigation === 'ready' &&
    document.querySelector('#next')?.disabled === false`);
  await next();
  await mode('newplan');
  await waitFor('document.querySelector("#next")?.disabled === false');
  await next();
  if (failures === 1) {
    await mode('design');
    await evaluate('document.querySelector("[data-a=sample]").click()');
    await waitFor('document.querySelector("#next")?.disabled === false');
    await next();
    await mode('preview');
    assert.equal(await evaluate(`${notice}.hidden`), true);
  } else {
    await waitFor(`!${notice}.hidden && !document.querySelector('.np.filing, .np.leaving')`);
    await mode('newplan');
    const words = await evaluate(`${notice}.innerText`);
    assert.ok(words.includes(lang === 'zh' ? '页面文件没加载出来。' : 'A page file could not be loaded.'), words);
    assert.ok(words.includes(lang === 'zh' ? '刷新一下页面。' : 'Refresh the page.'), words);
    await evaluate(`${notice}.querySelector('button').click()`);
    assert.equal(await evaluate(`${notice}.hidden`), true);
    // The failure is not cached: the next click loads the file over a fresh URL and goes on.
    await next();
    await mode('design');
    assert.equal(await evaluate(`${notice}.hidden`), true);
  }
  assert.equal(requests.length, failures + 1, JSON.stringify(requests));
  assert.equal(requests[0], '');
  for (const retry of requests.slice(1)) assert.match(retry, /^\?_dp_retry=\d+-\d+$/);
  assert.deepEqual(await evaluate('window.scriptErrors'), []);
}

try {
  browser = launchBrowser(chosen, join(dir, 'profile'), ['--mute-audio', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--remote-debugging-port=0', 'about:blank'], {disableGpu: true, stdio: 'ignore'});
  const port = await devToolsPort(browser);
  const tabs = await fetch('http://127.0.0.1:' + port + '/json/list').then(response => response.json());
  socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
    if (message.method !== 'Fetch.requestPaused') return;
    const {requestId, request} = message.params;
    const url = new URL(request.url);
    if (url.pathname === target) requests.push(url.search);
    const response = url.pathname === target && requests.length <= failCount
      ? cdp('Fetch.failRequest', {requestId, errorReason: 'Failed'})
      : cdp('Fetch.continueRequest', {requestId});
    response.catch(error => { interceptError = error; });
  };
  await cdp('Page.enable');
  await cdp('Network.enable');
  await cdp('Network.setCacheDisabled', {cacheDisabled: true});
  await cdp('Fetch.enable', {patterns: ['design.js', 'sfx.js'].map(module => ({urlPattern: fixture.origin + '/home/' + module + '*'}))});
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source: `
    if (location.origin === ${JSON.stringify(fixture.origin)}) {
      localStorage.setItem('dp-lang', new URLSearchParams(location.search).get('retryLang'));
      localStorage.setItem('dp-motion', 'off');
      localStorage.setItem('dp-sound', 'off');
      window.scriptErrors = [];
      addEventListener('error', event => { if (event.message) scriptErrors.push(event.message); });
      addEventListener('unhandledrejection', event => scriptErrors.push(String(event.reason)));
    }`});
  await exercise('en', 1);
  await exercise('zh', 2);
  await exercise('en', 2);
  await exercise('en', 1, 'sfx.js');
  console.log('PASS 4 module retry scenarios: startup, editor and preview recover, bilingual refresh notice after two failures, next click retries.');
} finally {
  await stopBrowser(browser, socket);
  await fixture.close();
  removeProfile(dir, tmpdir());
}
