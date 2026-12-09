// Run from the worktree with TEMP and DP_TEST_BROWSER set as in CARD_REPORT.md.
// Write the legacy canvas PNGs and their portable work inputs to the supplied scratch folder.
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {tmpdir} from 'node:os';
import {extname, join, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {devToolsPort, launchBrowser, removeProfile, selectBrowser, stopBrowser} from '../../tests/browser.mjs';

const output = resolve(process.argv[2]);
const web = fileURLToPath(new URL('../../discprobe/web/', import.meta.url));
const browser = selectBrowser();
assert(browser.shell && browser.executable.toLowerCase().replaceAll('\\', '/').startsWith('d:/studio/kit/browsers/'));
const harness = `
export async function captureGrating(documentWork) {
  const {setWorksForTest} = await import('./pastworks/works.mjs');
  setWorksForTest({mock:true});
  api = {lang: () => 'en'};
  const layers = documentWork.layers.map(layer => {
    const {width:w, height:h, rgba} = layer.raster;
    const pixels = Uint8ClampedArray.from(atob(rgba), ch => ch.charCodeAt(0));
    return {...layer, w, h, px: new ImageData(pixels, w, h), drawOptions: {willReadFrequently:true}};
  });
  const plan = S = {...documentWork, layers};
  const fetchBefore = globalThis.fetch;
  const stopAtRun = new Error('Captured legacy request');
  const pngs = [];
  let args;
  globalThis.fetch = async (url, request) => {
    if (url === '/api/grating-picture') {
      pngs.push((await blobURL(request.body)).split(',')[1]);
      return Response.json({id: String(pngs.length)});
    }
    if (url === '/api/run') {
      ({args} = JSON.parse(request.body));
      throw stopAtRun;
    }
    return fetchBefore(url, request);
  };
  try { await makeGratingFile(plan, plan.groups[0], {path:'geometry.json'}, () => {}, {stop() {}}); }
  catch (error) { if (error !== stopAtRun) throw error; }
  finally { globalThis.fetch = fetchBefore; }
  return {pngs, args};
}`;

const mime = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json'};
const server = createServer(async (req, res) => {
  if (req.url === '/') {
    res.writeHead(200, {'Content-Type': 'text/html'}).end('<!doctype html><title>Grating raster comparison</title>');
    return;
  }
  try {
    const path = resolve(web, '.' + decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname));
    if (!path.startsWith(resolve(web) + sep) || /b[l]ind/i.test(path) || !mime[extname(path)]) {
      res.writeHead(404).end();
      return;
    }
    const body = await readFile(path, 'utf8');
    res.writeHead(200, {'Content-Type': mime[extname(path)]})
      .end(req.url === '/home/design.js' ? body + '\n' + harness : body);
  } catch {
    res.writeHead(404).end();
  }
});

function layer(id, w, h, props = {}, alpha = false) {
  const pixels = Buffer.alloc(w * h * 4);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const k = (j * w + i) * 4;
    pixels[k] = Math.floor(255 * i / (w - 1));
    pixels[k + 1] = Math.floor(255 * j / (h - 1));
    pixels[k + 2] = ((Math.floor(i / 4) + Math.floor(j / 6) + id) % 2) * 230;
    pixels[k + 3] = alpha ? Math.floor(255 * ((i + j) % 23) / 22) : 255;
  }
  return {id, kind: 'image', name: `View ${id}`, group: 'g', angle: [0, 6, -2.5][id - 1],
    x: 39, y: 0, width: w * .06, rot: 0, opacity: 1, visible: id === 1,
    ...props, raster: {width: w, height: h, rgba: pixels.toString('base64')}};
}

const cases = {
  aligned: [layer(1, 48, 36), layer(2, 48, 36)],
  rotation: [layer(1, 72, 54, {width: 8, rot: 28, y: -2.1}), layer(2, 72, 54, {width: 7, rot: -37})],
  scaling: [layer(1, 20, 15, {width: 9.7}), layer(2, 220, 160, {width: 3.4, x: 40.33})],
  clipping: [layer(1, 78, 52, {width: 15, x: 58.8, y: -7.2}), layer(2, 52, 78, {width: 10.1, x: 58.8, y: -6, rot: -25})],
  opacity: [layer(1, 52, 40, {width: 8, opacity: .71}, true), layer(2, 61, 39, {width: 8, opacity: .5, x: 41.25}, true)],
  overlap: [layer(1, 56, 42, {width: 7, x: 38.1, rot: 12}), layer(2, 49, 32, {width: 6, y: 1.2, opacity: .67}, true),
    layer(3, 72, 51, {width: 8, x: 41.2, y: -1.9, rot: -8})],
};

await mkdir(output, {recursive: true});
const profile = await mkdtemp(join(tmpdir(), 'grating-raster-'));
let child, socket;
try {
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const origin = `http://127.0.0.1:${server.address().port}`;
  child = launchBrowser(browser, profile, ['--disable-component-update', '--no-proxy-server',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1', '--remote-debugging-port=0', 'about:blank'],
  {disableGpu: true, stdio: 'ignore'});
  const port = await devToolsPort(child);
  const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  let seq = 0;
  const pending = new Map();
  let pageLoaded;
  socket.onmessage = ({data}) => {
    const reply = JSON.parse(data);
    if (reply.method === 'Page.loadEventFired') pageLoaded?.();
    const handlers = pending.get(reply.id);
    if (!handlers) return;
    pending.delete(reply.id);
    if (reply.error) handlers.reject(Error(JSON.stringify(reply.error)));
    else handlers.resolve(reply.result);
  };
  const cdp = (method, params) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, {resolve, reject});
    socket.send(JSON.stringify({id, method, params}));
  });
  const {product, revision} = await cdp('Browser.getVersion');
  await cdp('Page.enable');
  const loaded = new Promise(resolve => { pageLoaded = resolve; });
  const nav = await cdp('Page.navigate', {url: origin});
  assert.equal(nav.errorText, undefined);
  await loaded;
  for (const [name, layers] of Object.entries(cases)) {
    const doc = {format: 'disc-probe design', version: 2, media: 'dvd', name, layers,
      groups: [{id: 'g', mode: 'grating', axis: name === 'overlap' ? 'y' : 'x'}]};
    const expression = `import(${JSON.stringify(origin + '/home/design.js')}).then(m => m.captureGrating(${JSON.stringify(doc)}))`;
    const result = await cdp('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    assert(!result.exceptionDetails, result.exceptionDetails?.exception?.description);
    const {args, pngs} = result.result.value;
    assert.equal(pngs.length, layers.length);
    const dir = join(output, name);
    await mkdir(dir, {recursive: true});
    await writeFile(join(dir, 'work.json'), JSON.stringify(doc));
    await writeFile(join(dir, 'legacy.json'), JSON.stringify(args));
    for (const [i, png] of pngs.entries()) await writeFile(join(dir, `legacy-${i}.png`), Buffer.from(png, 'base64'));
  }
  await writeFile(join(output, 'browser.json'), JSON.stringify({product, revision, cases: Object.keys(cases)}));
  console.log(`Captured ${Object.keys(cases).length} grating groups in ${product}`);
} finally {
  await stopBrowser(child, socket);
  await new Promise(resolve => server.close(resolve));
  removeProfile(profile, tmpdir());
}
