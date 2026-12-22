// The phone page's first screen at real phone sizes: the shutter row never covers the viewfinder or a problem's Retry.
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
const config = JSON.stringify({run: 'geo-X-20261123-160001', token: 'fixture'});
const html = (await readFile(new URL('../discprobe/web/phone/index.html', import.meta.url), 'utf8')).replace('__PHOTO_CONFIG__', config);
const listing = extra => ['application/json', JSON.stringify({photos: [], ...extra})];
const routes = new Map([['/phone/fixture', ['text/html; charset=utf-8', html]]]);
const fixture = await serveBrowserFixture(routes);
const SIZES = [[844, 390], [667, 375], [932, 430], [360, 640], [375, 667], [390, 720], [390, 844]];
let browser, socket, directory, sequence = 0, checked = 0;
const pending = new Map();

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
async function js(expression) {
  const reply = await cdp('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
  assert.ok(!reply.exceptionDetails, reply.exceptionDetails?.exception?.description);
  return reply.result.value;
}
const size = (width, height) => cdp('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: true});
async function open(state) {
  await size(390, 844);
  await cdp('Page.navigate', {url: `${fixture.origin}/phone/fixture?${++checked}`});
  const until = Date.now() + 20000;
  while (await js(`document.querySelector('#link')?.dataset.state`) !== state) {
    assert.ok(Date.now() < until, 'the page never reached state ' + state);
    await delay(50);
  }
  await js('document.fonts.ready.then(() => true)');
}
const boxes = () => js(`(() => {
  const box = s => { const r = document.querySelector(s)?.getBoundingClientRect(); return r && {top: r.top, bottom: r.bottom, height: r.height}; };
  return {finder: box('.finder'), controls: box('.controls'), retry: box('#problem button'), problem: box('#problem'),
    sideways: document.documentElement.scrollWidth - innerWidth, height: innerHeight};
})()`);

try {
  directory = await mkdtemp(join(tmpdir(), 'phone-layout-'));
  browser = launchBrowser(chosen, join(directory, 'profile'), ['--mute-audio', '--no-proxy-server', '--remote-debugging-port=0', 'about:blank'],
    {disableGpu: true, stdio: 'ignore'});
  const tabs = await fetch(`http://127.0.0.1:${await devToolsPort(browser)}/json/list`).then(r => r.json());
  socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => { const message = JSON.parse(data); pending.get(message.id)?.(message); pending.delete(message.id); };
  await cdp('Page.enable');
  await cdp('Network.enable');
  for (const language of ['zh-CN', 'en-US']) {
    await cdp('Emulation.setUserAgentOverride', {userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) Chrome/154.0.0.0 Mobile', acceptLanguage: language});
    // a target disc's number adds a line above the viewfinder
    for (const extra of [{}, {disc_id: 'T1'}]) {
      routes.set('/api/photos', listing(extra));
      await cdp('Network.setBlockedURLs', {urls: []});
      await open('ok');
      for (const [width, height] of SIZES) {
        await size(width, height);
        const at = `${language} ${width}x${height} ${JSON.stringify(extra)}`, b = await boxes();
        assert.ok(b.finder.height >= 108 && b.finder.bottom <= b.controls.top + .5, `${at}: the shutter row covers the viewfinder ${JSON.stringify(b)}`);
        assert.ok(b.controls.bottom <= b.height + .5, `${at}: shutter off the first screen`);
        assert.equal(b.sideways, 0, at);
      }
    }
    // the computer cannot be reached: the steps and Retry take the viewfinder's place, with nothing over them
    await cdp('Network.setBlockedURLs', {urls: ['*/api/photos*']});
    await open('bad');
    for (const [width, height] of SIZES) {
      await size(width, height);
      const at = `${language} ${width}x${height} unreachable`, b = await boxes();
      assert.ok(b.retry.height >= 44 && b.problem.bottom <= b.controls.top + .5, `${at}: the shutter row covers Retry ${JSON.stringify(b)}`);
      assert.equal(b.finder.height, 0, at);
      assert.equal(b.sideways, 0, at);
    }
  }
  console.log(`PASS the phone page's first screen at ${SIZES.length} sizes, two languages, with and without a problem`);
} finally {
  await stopBrowser(browser, socket);
  await fixture.close();
  if (directory) removeProfile(directory, tmpdir());
}
