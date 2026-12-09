// Exercise the final Canvas 2D composition, including fractional zoom and clipped discs.
import assert from 'node:assert/strict';
import {mkdtemp} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';
import {launchBrowser, removeProfile, selectBrowser, stopBrowser} from './browser.mjs';
import {serveBrowserFixture} from './browser_fixtures.mjs';

const fixture = await serveBrowserFixture(new Map([['/home/stage-test.html', ['text/html',
  `<body><script type="module">
  import {drawLampStage, lampStage} from './design/lamp-stage.mjs';
  const asked = new URLSearchParams(location.search).get('lampStage');
  const expected = asked === 'none' ? null : asked === 'bench' ? 'bench' : 'studio';   // studio is the default
  const canvas = document.createElement('canvas'), g = canvas.getContext('2d', {willReadFrequently:true});
  canvas.width = 407; canvas.height = 299;
  const dpr = 1.5, s = 2.43, squash = .88, cx = 113.6, cy = 82.3;
  const view = {w:canvas.width/dpr, h:canvas.height/dpr, cx, cy, s, squash, dpr};
  const ring = [32.6,52.2], pose = {camera:[0,70,330], flash:[-45,90,330]};
  g.setTransform(dpr,0,0,dpr,0,0);
  g.fillStyle = '#243051'; g.fillRect(0,0,view.w,view.h);
  const pixels = () => g.getImageData(0,0,canvas.width,canvas.height).data;
  const before = pixels();
  drawLampStage(g, view, pose, ring, [[24,31]], true);
  const after = pixels();
  let art = 0, changedArt = 0, changedElsewhere = 0;
  for (let y=0; y<canvas.height; y++) for (let x=0; x<canvas.width; x++) {
    const r = Math.hypot(((x+.5)/dpr-cx)/s, ((y+.5)/dpr-cy)/(s*squash));
    const i = 4*(y*canvas.width+x);
    const changed = before.subarray(i,i+4).some((v,k) => v !== after[i+k]);
    if (r >= ring[0] && r <= ring[1]) { art++; changedArt += changed; }
    else changedElsewhere += changed;
  }
  document.body.textContent = art > 1000 && !changedArt &&
    (expected === null ? !lampStage && !changedElsewhere : expected === lampStage && changedElsewhere > 1000)
    ? 'STAGE_PASS' : JSON.stringify({expected,lampStage,art,changedArt,changedElsewhere});
  </script></body>`]]]));
const browser = selectBrowser();
assert.ok(browser.shell);
try {
  for (const stage of ['none', 'unknown', 'bench', 'studio']) {
    const folder = await mkdtemp(join(tmpdir(), 'stage-check-'));
    let child;
    try {
      child = launchBrowser(browser, folder, ['--dump-dom', fixture.origin + '/home/stage-test.html?lampStage=' + stage],
        {disableGpu:true, stdio:['ignore','pipe','ignore']});
      let output = '';
      child.stdout.on('data', chunk => output += chunk);
      const [code] = await once(child, 'close');
      assert.equal(code, 0);
      assert.match(output, /<body>STAGE_PASS<\/body>/);
    } finally {
      if (child) await stopBrowser(child);
      removeProfile(folder, tmpdir());
    }
  }
} finally { await fixture.close(); }
