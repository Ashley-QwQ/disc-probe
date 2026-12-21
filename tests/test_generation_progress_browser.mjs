import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {test} from 'node:test';
import {devToolsPortFile, launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const baseline = process.env.GENERATION_PROGRESS_BASELINE === '1';
const shots = process.env.GENERATION_PROGRESS_SHOTS;
const index = await readFile(new URL('../discprobe/web/home/index.html', import.meta.url), 'utf8');
const fixture = index.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '')
  .replace('<head>', '<head><base href="/home/">')
  .replace('</body>', '<script type="module" src="/fixture.mjs"></script></body>');

const harness = `
  import * as design from './home/design.js';
  import * as backend from './home/api.js';
  import {handshake} from './home/handshake.mjs';
  const lang = new URLSearchParams(location.search).get('lang');
  const root = document.documentElement;
  Object.assign(root.dataset, {lang, theme:'light', motion:'off', handshake:'fixture'});
  root.lang = lang === 'zh' ? 'zh-CN' : 'en';
  await handshake();
  // The fixture omits the home script that measures the folded wordmark.
  await document.fonts.ready;
  const mark = document.getElementById('wordmark');
  const p = mark.querySelector('.wm-p').getBoundingClientRect();
  const pLeft = .715 * parseFloat(getComputedStyle(mark).fontSize);
  root.style.setProperty('--wm-p', (pLeft - (p.left - mark.getBoundingClientRect().left)) + 'px');
  root.style.setProperty('--wm-w1', (pLeft + p.width) + 'px');
  const item = {id:'batch', name:'Lab DVD-R', kind:'batch', s:'good', geo:'results/batch',
    sectors:2295104, measured_mm:[24,58], media:'dvd'};
  const api = {$:id=>document.getElementById(id), lang:()=>lang, T:()=>({}), current:()=>({col:'dvd',item}),
    catalogue:()=>[item], reduce:true, backend, nextWhy(){}, placeDisc(){}, setTray(){}, setBack(){}, focusDisc(){},
    selectedDrive:()=>null, state:()=>({})};

  // Hold the real request's mocked response until the browser has shown time passing.
  const originalFetch = window.fetch;
  window.fetch = async (resource, options) => {
    if (resource === '/api/compose') await new Promise(resolve => { window.finishCompose = resolve; });
    return originalFetch(resource, options);
  };
  window.EventSource = class extends EventTarget {
    constructor(path) {
      super();
      if (path === '/api/events') window.sendJobEvent = (type, event) => {
        this.dispatchEvent(new MessageEvent(type, {data:JSON.stringify({job:'fixture', ...event})}));
      };
    }
    close() {}
  };

  const art = document.createElement('canvas'); art.width = art.height = 96;
  const ctx = art.getContext('2d');
  ctx.fillStyle = '#ddd'; ctx.fillRect(0, 0, 96, 96);
  ctx.fillStyle = '#332'; ctx.fillRect(10, 10, 76, 76);
  const blob = await new Promise(resolve => art.toBlob(resolve));
  design.start(api, {fly:false, newPlan:true});
  await design.editorActions().importFiles([new File([blob], 'picture.png', {type:'image/png'})]);
  document.getElementById('next').click();
  for (let i=0; i<100 && root.dataset.mode !== 'preview'; i++) await new Promise(resolve => setTimeout(resolve, 25));
  document.querySelector('.pv [data-v="design"]').click();
  document.getElementById('next').click();
  window.readProgress = () => {
    const bar = document.querySelector('.pv [role=progressbar]');
    return {
      stage: document.querySelector('.pv-prog b')?.textContent,
      label: bar?.getAttribute('aria-label'),
      percent: bar?.hasAttribute('aria-valuenow') ? Number(bar.getAttribute('aria-valuenow')) : null,
      fraction: Number(bar?.firstChild.style.getPropertyValue('--f')),
      elapsed: document.querySelector('.pv-elapsed')?.textContent ?? null,
    };
  };
`;

const stages = [
  [1, 'Preparing the image design', '正在准备图样'],
  [3, 'Loading the artwork and labels', '正在加载图样和标签'],
  [5, 'Resolving the measurement geometry', '正在确定测量几何'],
  [7, 'Checking the output space and image layout', '正在检查镜像布局和剩余空间'],
  [10, 'Preparing the sector writer', '正在准备写入扇区'],
  [60, 'writing the image', '正在写镜像'],
  [97, 'Checking what was written...', '正在检查写入的内容…'],
  [99, 'Saving the preview', '正在保存预览'],
  [100, 'Image ready', '刻录文件已就绪'],
];

test('generation shows elapsed compose time and bilingual image stages, with a fallback for older cores',
  {timeout:60000}, async () => {
    const browser = selectBrowser();
    assert.ok(browser.shell, 'Use chrome-headless-shell');
    const parent = await mkdtemp(join(tmpdir(), 'generation-progress-'));
    const profile = join(parent, 'profile');
    await mkdir(profile);
    if (shots) await mkdir(shots, {recursive:true});
    const json = value => ['application/json', JSON.stringify(value)];
    const routes = new Map([
      ['/fixture', ['text/html; charset=utf-8', fixture]],
      ['/fixture.mjs', ['text/javascript; charset=utf-8', harness]],
      ['/gui.json', json({required_api:'>=1.0 <2', required_capabilities:[], optional_capabilities:['works']})],
      ['/api/version', json({api_version:'1.11', capabilities:[]})],
      ['/api/state', json({})],
      ['/api/compose', json({design_npy:'designs/fixture.npy', textures:['B9','A5']})],
      ['/api/run', json({job:'fixture'})],
      ['/api/iso', json({path:'iso/fixture.iso', bytes:262144, sectors:128})],
    ]);
    if (baseline) {
      for (const path of ['/home/design.js', '/home/preview.js']) {
        routes.set(path, ['text/javascript', execFileSync('git', ['show', `153edc8:discprobe/web${path}`], {encoding:'utf8'})]);
      }
    }
    const server = await serveBrowserFixture(routes);
    const child = launchBrowser(browser, profile, ['--mute-audio','--no-sandbox',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--remote-debugging-port=0','about:blank'],
    {disableGpu:true, stdio:'ignore'});
    let socket;
    try {
      async function until(check, why) {
        for (let i=0; i<150; i++) {
          const result = await check();
          if (result) return result;
          await delay(50);
        }
        assert.fail(why);
      }
      const port = await until(async () => (await readFile(devToolsPortFile(child), 'utf8').catch(()=> '')).split(/\r?\n/)[0],
        'Headless browser started');
      const [page] = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      socket = new WebSocket(page.webSocketDebuggerUrl);
      await once(socket, 'open');
      let seq = 0;
      const pending = new Map();
      socket.onmessage = ({data}) => {
        const {id, error, result} = JSON.parse(data);
        pending.get(id)?.(error, result);
      };
      const cdp = (method, params={}) => new Promise((resolve, reject) => {
        const id = ++seq;
        const timer = setTimeout(() => { pending.delete(id); reject(Error(method+' timed out')); }, 10000);
        pending.set(id, (error, result) => {
          clearTimeout(timer); pending.delete(id);
          if (error) reject(Error(error.message)); else resolve(result);
        });
        socket.send(JSON.stringify({id, method, params}));
      });
      const run = async expression => {
        const result = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
        assert.ok(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
        return result.result.value;
      };
      const capture = async (lang, phase) => {
        if (!shots) return;
        const {data} = await cdp('Page.captureScreenshot', {format:'png'});
        await writeFile(join(shots, `${baseline ? 'before' : 'after'}-${lang}-${phase}.png`), Buffer.from(data, 'base64'));
      };
      const progress = () => run('readProgress()');
      const send = (type, event) => run(`sendJobEvent(${JSON.stringify(type)}, ${JSON.stringify(event)})`);
      await cdp('Page.enable');
      await cdp('Emulation.setDeviceMetricsOverride', {width:1440, height:1000, deviceScaleFactor:1, mobile:false});

      for (const lang of ['zh','en']) {
        const zh = lang === 'zh', generic = zh ? '正在生成刻录文件…' : 'Making the burn file…';
        for (const mode of baseline ? ['named'] : ['named','legacy']) {
          const path = `/fixture?lang=${lang}&mode=${mode}`;
          await cdp('Page.navigate', {url:server.origin+path});
          await until(() => run(`location.pathname+location.search===${JSON.stringify(path)} &&
            !!window.finishCompose && !!window.readProgress`), 'Composition request is pending');
          const first = await progress();
          assert.equal(first.percent, null);
          assert.equal(first.stage, baseline
            ? (zh ? '正在画整张盘的设计图…' : 'Drawing the whole disc…')
            : (zh ? '正在合成材质' : 'Composing material labels'));
          assert.equal(first.label, first.stage);
          if (baseline) await delay(1100);
          else {
            assert.match(first.elapsed, zh ? /^已用 \d+ 秒$/ : /^Elapsed: \d+ s$/);
            await until(async () => (await progress()).elapsed !== first.elapsed, 'The elapsed time advances while waiting');
          }
          if (mode === 'named') await capture(lang, 'compose');
          await run('finishCompose()');
          await until(async () => {
            const failure = await run('document.querySelector(".pv-err")?.textContent');
            assert.ok(!failure, failure);
            return run('!!window.sendJobEvent');
          }, 'Image EventSource opened');
          const start = await progress();
          assert.equal(start.elapsed, null);
          assert.equal(start.percent, null);
          assert.equal(start.fraction, 0);

          let previous = 0;
          for (const [percent, english, chinese] of stages) {
            const fraction = percent / 100;
            await send('progress', mode === 'named' ? {fraction, stage:english} : {fraction});
            const current = await progress();
            assert.equal(current.stage, baseline || mode === 'legacy' ? generic : zh ? chinese : english);
            assert.equal(current.label, current.stage);
            assert.equal(current.percent, percent);
            assert.equal(current.fraction, fraction);
            assert.ok(current.fraction >= previous);
            previous = current.fraction;
            if (mode === 'named' && percent === 60) {
              await send('progress', {fraction:.51, stage:english});
              await send('progress', {job:'other', fraction:.99, stage:'Saving the preview'});
              assert.deepEqual(await progress(), current);
            }
            if (mode === 'named' && [5,97].includes(percent)) await capture(lang, `image-${percent}`);
          }
          await send('done', {exit:0});
          await until(() => run('document.documentElement.dataset.mode !== "preview"'), 'Successful file proceeds from preview');
        }
      }
    } finally {
      await stopBrowser(child, socket);
      await server.close();
      removeProfile(profile, parent);
    }
  });
