// The photo strip's remove buttons (capability photo-delete): one × per photo, "remove all" by the count that needs a
// second press within 4 s, keyboard focus kept through both, and a refused remove (a read is running, 409) that
// keeps every photo and says why. Runs photocal-preview.html with a stand-in host in chrome-headless-shell.
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdtemp, readFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const preview = await readFile(new URL('../discprobe/web/home/photocal-preview.html', import.meta.url), 'utf8');
const html = preview
  .replace('onBack: () =>', `onRemove: async list => {
          window.removed.push(list.map(p => p.name));
          if (window.refuse) throw Object.assign(new Error('照片正在读，读完再删 / The photos are being read; remove them when it has finished'), {status: 409, code: 'photo_read_running'});
        },
        onBack: () =>`)
  .replace('labels(); mount();', 'labels(); mount(); window.removed = []; window.pageRef = () => page;');
assert.notEqual(html, preview, 'the preview page changed: update this fixture');
const server = await serveBrowserFixture(new Map([['/home/photo-remove.html', ['text/html; charset=utf-8', html]]]));
const dir = await mkdtemp(join(tmpdir(), 'photo-remove-'));
let browser, socket, sequence = 0;
const pending = new Map();
const cdp = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++sequence; pending.set(id, {resolve, reject}); socket.send(JSON.stringify({id, method, params}));
});
async function run(expression) {
  const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
  assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
  return result.result.value;
}
async function until(expression, label) {
  for (let i = 0; i < 200; i++) { if (await run(expression)) return; await delay(50); }
  assert.fail('Timed out: ' + label);
}
async function enter(selector) {
  await run(`document.querySelector(${JSON.stringify(selector)}).focus()`);
  await cdp('Input.dispatchKeyEvent', {type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r'});
  await cdp('Input.dispatchKeyEvent', {type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13});
}
const focused = () => run(`document.activeElement?.dataset?.removePhoto ?? document.activeElement?.dataset?.pc ?? document.activeElement?.tagName`);
const clearText = () => run(`document.querySelector('.pc-strip-clear').textContent`);

try {
  const chosen = selectBrowser();
  assert.ok(chosen.shell, 'This test requires chrome-headless-shell');
  browser = launchBrowser(chosen, dir, ['--mute-audio', '--remote-debugging-port=0', 'about:blank'], {disableGpu: true, windowsHide: true, stdio: 'ignore'});
  let port;
  for (let i = 0; i < 200 && !port; i++) { port = (await readFile(devToolsPortFile(browser), 'utf8').catch(() => '')).split(/\r?\n/)[0]; if (!port) await delay(50); }
  const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  socket.onmessage = ({data}) => {
    const {id, result, error} = JSON.parse(data), reply = pending.get(id);
    if (!reply) return;
    pending.delete(id);
    if (error) reply.reject(Error(JSON.stringify(error))); else reply.resolve(result);
  };
  await cdp('Emulation.setDeviceMetricsOverride', {width: 1280, height: 860, deviceScaleFactor: 1, mobile: false});
  await cdp('Page.navigate', {url: server.origin + '/home/photo-remove.html'});
  await until('!!window.pageRef', 'photo page mounted');
  assert.equal(await run(`document.querySelector('.pc-strip-clear').hidden`), true, 'no photos: nothing to remove');
  await run(`(async () => {
    const files = [];
    for (const [i, colour] of ['#a8693c', '#3c6aa8', '#6aa83c', '#a83c6a'].entries()) {
      const canvas = document.createElement('canvas'); canvas.width = 400; canvas.height = 300;
      const g = canvas.getContext('2d'); g.fillStyle = colour; g.fillRect(0, 0, 400, 300);
      files.push(new File([await new Promise(r => canvas.toBlob(r))], 'shot-' + (i + 1) + '.png', {type: 'image/png'}));
    }
    await pageRef().addPhotos(files);
  })()`);
  await until(`document.querySelectorAll('.pc-thumb-remove').length === 4`, 'a remove button per photo');
  assert.equal(await run(`document.querySelector('[data-remove-photo="2"]').getAttribute('aria-label')`), '删除第 3 张');
  assert.equal(await clearText(), '全部删除');
  // "remove all" sits by the count, not at the end of the scrolling strip
  assert.equal(await run(`!!document.querySelector('.pc-section-title .pc-strip-clear') && !document.querySelector('.pc-strip .pc-strip-clear')`), true);

  // one × with the keyboard: that photo goes, focus moves to the × now in its place
  await enter('[data-remove-photo="1"]');
  await until(`document.querySelectorAll('.pc-thumb-remove').length === 3`, 'one photo removed');
  assert.deepEqual(await run('window.removed'), [['shot-2.png']]);
  assert.equal(await focused(), '1');

  // "remove all": the first press only asks and keeps focus; the question lapses after 4 s
  await enter('.pc-strip-clear');
  assert.equal(await clearText(), '确认');
  assert.equal(await focused(), 'remove-all');
  assert.equal(await run(`document.querySelector('.pc-strip-clear').hasAttribute('data-armed')`), true);
  assert.equal(await run(`document.querySelector('.pc-strip-clear').getAttribute('aria-label')`), '全部删除 · 确认');
  await until(`document.querySelector('.pc-strip-clear').textContent === '全部删除'`, 'the question lapses');
  assert.equal(await focused(), 'remove-all');
  assert.equal((await run('window.removed')).length, 1, 'nothing removed by one press');

  // refused while a read runs (409): every photo stays, the page says why, focus stays on the button
  await run('window.refuse = true');
  await enter('[data-remove-photo="0"]');
  await until(`/读完再删/.test(document.querySelector('.pc-message')?.textContent ?? '')`, 'busy message');
  assert.equal(await run(`document.querySelector('.pc-message').textContent.trim()`), '照片正在读，读完再删。');
  assert.equal(await run(`document.querySelectorAll('.pc-thumb-remove').length`), 3);
  assert.equal(await run(`[...document.querySelectorAll('.pc-thumb-remove')].some(b => b.disabled)`), false);
  assert.equal(await focused(), '0');

  // allowed again: two presses remove the rest and the page is empty
  await run('window.refuse = false');
  await enter('.pc-strip-clear');
  await enter('.pc-strip-clear');
  await until(`document.querySelectorAll('.pc-thumb-remove').length === 0`, 'all removed');
  assert.deepEqual((await run('window.removed')).at(-1), ['shot-1.png', 'shot-3.png', 'shot-4.png']);
  assert.equal(await run(`document.querySelector('.pc-strip-clear').hidden`), true);
  assert.equal(await run(`document.querySelector('.pc-photo-count').textContent`), '0 张');

  console.log('PASS photo remove: per-photo ×, two-press remove all, keyboard focus, refused while reading');
} finally {
  socket?.close();
  await stopBrowser(browser);
  await server.close();
  await rm(dir, {recursive: true, force: true, maxRetries: 5});
}
