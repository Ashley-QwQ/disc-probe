// Shipped lobby and real local import API, with no optical devices.
import assert from 'node:assert/strict';
import {spawn, spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, realpath, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {test} from 'node:test';
import {setTimeout as delay} from 'node:timers/promises';
import {devToolsPortFile, launchBrowser, selectBrowser, stopBrowser} from './browser.mjs';

async function until(check, label) {
  for (let i = 0; i < 250; i++) {
    const result = await check();
    if (result) return result;
    await delay(100);
  }
  throw Error(label);
}

test('the lobby imports old works, presets and results once', {timeout: 100000}, async () => {
  const shell = selectBrowser();
  assert(shell.shell, 'use chrome-headless-shell for this test');
  const temp = await realpath(tmpdir());
  const root = await mkdtemp(join(temp, 'dp-import-data-'));
  const old = join(root, 'disc-probe-0.9.1');
  const current = join(root, 'disc-probe-1.0.0');
  const env = {...process.env, PYTHONPATH: resolve('.'), LOCALAPPDATA: join(root, 'state')};
  const python = process.env.PYTHON || 'python';
  let browser, server, socket, address;
  try {
    const run = join(old, 'results', 'geo-H-20261201-120000');
    await mkdir(run, {recursive: true});
    await mkdir(join(old, 'presets'));
    await mkdir(current);
    await writeFile(join(run, 'summary.json'), JSON.stringify({
      fit: {media: 'dvd', u: 180000, v: 5.5, chi2_per_dof: 1},
      identity: {disc: 'TEST-MID', drive: 'Fixture'},
    }));
    await writeFile(join(old, 'presets', 'saved.json'), JSON.stringify({
      preset: {id: 'old-preset', displayName: 'Imported fixture preset', totalSectors: 2295104,
        innerRadiusMm: 25, outerRadiusMm: 58},
    }));
    const fixture = spawnSync(python, ['-B', '-c',
      'from discprobe.works import Store; Store().new("Imported fixture work")'],
    {cwd: old, env, encoding: 'utf8', windowsHide: true});
    assert.equal(fixture.status, 0, fixture.stderr);
    server = spawn(python, ['-X', 'utf8', '-B', '-m', 'discprobe', 'webui', '--local-only',
      '--no-drives', '--new-instance', '--port', '0'], {cwd: current, env, windowsHide: true});
    let output = '', stderr = '';
    server.stdout.on('data', chunk => { output += chunk; });
    server.stderr.on('data', chunk => { stderr += chunk; });
    address = await until(() => {
      assert.equal(server.exitCode, null, stderr);
      return /^http:\/\/127\.0\.0\.1:\d+\/home\/\?token=[\w-]+/m.exec(output)?.[0];
    }, 'the drive-free web service did not start');
    const origin = new URL(address).origin;
    browser = launchBrowser(shell, join(root, 'profile'),
      ['--mute-audio', '--no-sandbox', '--remote-debugging-port=0', 'about:blank'],
      {disableGpu: true, stdio: 'ignore'});
    const port = await until(async () => {
      const value = await readFile(devToolsPortFile(browser), 'utf8').catch(() => '');
      return value.split(/\r?\n/)[0];
    }, 'headless shell did not start');
    const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
    await once(socket, 'open');
    let seq = 0;
    const pending = new Map();
    socket.addEventListener('message', event => {
      const message = JSON.parse(event.data);
      pending.get(message.id)?.(message);
    });
    const send = (method, params = {}) => new Promise((ok, fail) => {
      const id = ++seq;
      const timer = setTimeout(() => { pending.delete(id); fail(Error(method + ' timed out')); }, 15000);
      pending.set(id, message => {
        clearTimeout(timer);
        pending.delete(id);
        if (message.error) fail(Error(JSON.stringify(message.error)));
        else ok(message.result);
      });
      socket.send(JSON.stringify({id, method, params}));
    });
    const evaluate = async expression => {
      const result = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
      assert(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
      return result.result.value;
    };
    // A click or reload can replace the page while a poll is in flight; poll again in the new page.
    const settled = error => /navigated or closed|Cannot find context|context was destroyed/.test(error.message);
    const wait = expression => until(() => evaluate(expression).catch(error => {
      if (settled(error)) return false;
      throw error;
    }), expression);
    const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
    const prompt = '#import-data-prompt', dialog = '#import-data-dialog';
    await send('Page.addScriptToEvaluateOnNewDocument', {source: `
      localStorage.setItem('dp-lang', 'zh');
      localStorage.setItem('dp-motion', 'off');
    `});
    await send('Emulation.setDeviceMetricsOverride', {width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false});
    await send('Page.navigate', {url: address});
    await wait(`!!document.querySelector('${prompt} [data-open]')?.getBoundingClientRect().width`);
    assert.match(await evaluate(`document.querySelector('${prompt}').innerText`), /从旧版本导入作品、预设和测量记录/);
    await click(`${prompt} [data-open]`);
    assert.match(await evaluate(`document.querySelector('${dialog} select').selectedOptions[0].textContent`),
      /disc-probe-0\.9\.1 .*0\.9\.1.* [KMGT]?(?:i)?B/);
    assert(await evaluate(`document.querySelector('${dialog} [value="import"]').disabled`));
    await click(`${dialog} [value="preview"]`);
    await wait(`document.querySelector('${dialog} [value="import"]')?.disabled === false`);
    assert.match(await evaluate(`document.querySelector('${dialog} ul').textContent`), /summary\.json/);
    assert.equal(await readFile(join(current, 'presets', 'saved.json')).catch(err => err.code), 'ENOENT');
    await click(`${dialog} [value="import"]`);
    await wait(`document.querySelector('${dialog} [role="status"]')?.textContent.includes('已复制或合并')`);
    await click(`${dialog} [value="close"]`);
    await click('#lobby-open');
    await wait(`[...document.querySelectorAll('.pw-cell-name')].some(el => el.textContent.includes('Imported fixture work'))`);
    await click('#back');
    await wait("!document.documentElement.dataset.mode");
    await click('#library');
    await wait("document.querySelector('#batch-list')?.textContent.includes('Imported fixture preset')");
    const library = await (await fetch(origin + '/api/catalogue')).json();
    assert(library.dvd.some(row => row.name === 'Imported fixture preset'));
    assert(library.dvd.some(row => row.mid === 'TEST-MID'));
    assert.deepEqual(await readFile(join(current, 'results', 'geo-H-20261201-120000', 'summary.json')),
      await readFile(join(run, 'summary.json')));
    await send('Page.reload');
    await wait("document.readyState === 'complete' && !!document.querySelector('.lb-hit') && !document.documentElement.dataset.mode");
    assert.equal(await evaluate(`!!document.querySelector('${prompt}')`), false);
  } finally {
    try { await stopBrowser(browser, socket); }
    finally {
      if (server?.exitCode === null) {
        const exited = once(server, 'exit');
        if (address) {
          const url = new URL(address);
          await fetch(url.origin + '/api/quit', {method: 'POST', signal: AbortSignal.timeout(3000),
            headers: {'X-Discprobe-Token': url.searchParams.get('token')}}).catch(() => {});
          await Promise.race([exited, delay(2500, undefined, {ref: false})]);
        }
        if (server.exitCode === null && server.signalCode === null) server.kill();
        await exited;
      }
      assert.equal(dirname(await realpath(root)), temp);
      await rm(root, {recursive: true, force: true, maxRetries: 10, retryDelay: 100});
    }
  }
});
