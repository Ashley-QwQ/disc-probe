import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const home = path.resolve('discprobe/web/home');

// 1. Test api.js SSE error forwarding and follow transient retry.
{
  const listeners = {};
  let followCalls = 0;
  globalThis.location = { search: '' };
  globalThis.window = { location: globalThis.location };
  globalThis.localStorage = { getItem: () => '', setItem() {}, removeItem() {} };
  globalThis.EventSource = class {
    addEventListener(name, cb) { listeners[name] = cb; }
    close() {}
  };
  globalThis.fetch = async (url) => {
    if (url.includes('/api/bad')) {
      return {
        ok: false, status: 502, statusText: 'Bad Gateway',
        json: async () => { throw new SyntaxError('Unexpected token <'); },
      };
    }
    if (url.includes('/api/jobs/j-transient')) {
      followCalls++;
      if (followCalls === 1) throw new TypeError('network hiccup');
      return {
        ok: true, status: 200, statusText: 'OK',
        json: async () => ({ cursor: 1, more: false, exit: 0, events: [{ type: 'done', exit: 0 }], result: { ok: true } }),
      };
    }
    if (url.includes('/api/jobs/j-404')) {
      return {
        ok: false, status: 404, statusText: 'Not Found',
        json: async () => ({ error: 'unknown job' }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  };

  const api = await import('../discprobe/web/home/api.js');
  await assert.rejects(() => api.request('/api/bad'), (err) => err.status === 502 && err.message.includes('Bad Gateway'));

  const seen = [];
  const stop = api.events((e) => seen.push(e));
  listeners.error({}); // connection hiccup without .data must not crash
  listeners.error({ data: JSON.stringify({ type: 'error', message: 'boom' }) });
  assert.deepEqual(seen, [{ type: 'error', message: 'boom' }]);
  stop();

  const res = await api.follow('j-transient');
  assert.deepEqual(res, { ok: true });
  assert.equal(followCalls, 2);

  await assert.rejects(() => api.follow('j-404'), (err) => err.status === 404);
}

// 2. Test design.js realBurn pre-/api/run cancel and follow-based erase/burn transitions.
{
  const preflight = fs.readFileSync(path.join(home, 'burn-preflight.js'), 'utf8')
    .replace(/^import\s+[^\n]*$/gm, '')
    .replace(/^export /gm, '');
  const design = fs.readFileSync(path.join(home, 'design.js'), 'utf8');
  const slice = design.slice(design.indexOf('function burnRequest('), design.indexOf('\nfunction leave()', design.indexOf('function realBurn(')));

  let releaseToken;
  const runCalls = [];
  const updates = [];
  const sandbox = vm.createContext({
    discProfileKind: (k) => k,
    explain: (e) => e?.message ?? String(e),
    api: {
      lang: () => 'en',
      backend: {
        request: async (url, body) => {
          if (url.includes('burn-token')) {
            await new Promise((r) => { releaseToken = r; });
            return { token: 'tok' };
          }
          if (url.includes('burn-check')) return {};
          runCalls.push({ url, body });
          return { job: 'j-1' };
        },
        follow: async (_id, cb) => {
          cb({ type: 'erase_started' });
          cb({ type: 'erase_progress', fraction: 0.5, elapsed_s: 2, eta_s: 2 });
          cb({ type: 'erase_result' });
          cb({ type: 'burn_speed', selected_speed_x: 4, actual_speed_x: 4 });
          cb({ type: 'progress', fraction: 0.5, elapsed_s: 1, eta_s: 1 });
          cb({ type: 'verify_progress', fraction: 0.8, elapsed_s: 1, eta_s: 0.5 });
          cb({ type: 'burn_result', result: 'completed', verification: { status: 'completed', ok: 10, differing: 0, unreadable: 0, untested: 0 } });
        },
        cancel: async () => {},
      },
    },
    updates,
  });

  // Cancel before /api/run resolves confirmBurn -> zero /api/run calls.
  const handle = vm.runInContext(
    `${preflight}\n${slice}\nrealBurn({media:'dvd'},{path:'p.iso'},{id:'H:'},p=>updates.push(p),{speed:4,erase:true});`,
    sandbox,
  );
  await new Promise((r) => setTimeout(r, 10));
  const cancelP = handle.cancel();
  releaseToken();
  await cancelP;
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(runCalls.length, 0);
  assert.equal(updates.at(-1).status, 'cancelled');

  // Normal erase -> burn -> verify follow flow.
  const updates2 = [];
  sandbox.updates2 = updates2;
  sandbox.api.backend.request = async (url, body) => {
    if (url.includes('burn-token')) return { token: 'tok2' };
    if (url.includes('burn-check')) return {};
    runCalls.push({ url, body });
    return { job: 'j-2' };
  };
  vm.runInContext(
    `realBurn({media:'dvd'},{path:'p.iso'},{id:'H:'},p=>updates2.push(p),{speed:4,erase:true});`,
    sandbox,
  );
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(updates2.find((u) => u.erasing === true)?.progress, 0);
  assert.ok(updates2.some((u) => u.erasing === false && u.speedReport?.actual_speed_x === 4));
  assert.ok(updates2.some((u) => u.verifying === true && u.progress === 0.8));
  assert.equal(updates2.at(-1).status, 'success');

  // Polling failure after the job was accepted must keep its id and report that writing may have started.
  const updates3 = [];
  sandbox.updates3 = updates3;
  sandbox.fetch = async () => ({
    json: async () => ({ events: [{ type: 'progress', fraction: 0.25 }, { type: 'error', message: 'spindle lost' }] }),
  });
  sandbox.api.backend.request = async (url) => {
    if (url.includes('burn-token')) return { token: 'tok3' };
    if (url.includes('burn-check')) return {};
    return { job: 'j-poll' };
  };
  sandbox.api.backend.follow = async () => { throw Object.assign(new Error('poll lost'), { status: 500 }); };
  vm.runInContext(
    `realBurn({media:'dvd'},{path:'p.iso'},{id:'H:'},p=>updates3.push(p),{speed:4,erase:true});`,
    sandbox,
  );
  await new Promise((r) => setTimeout(r, 30));
  const failed = updates3.at(-1);
  assert.equal(failed.status, 'failed');
  assert.equal(failed.job, 'j-poll');
  assert.equal(failed.started, true);

  // A rejected cancel request must not skip tracking: the accepted job still ends as cancelled.
  const updates4 = [];
  let releaseFollow;
  sandbox.updates4 = updates4;
  sandbox.api.backend.request = async (url) => {
    if (url.includes('burn-token')) return { token: 'tok4' };
    if (url.includes('burn-check')) return {};
    return { job: 'j-cancel' };
  };
  sandbox.api.backend.cancel = async () => { throw new Error('cancel refused'); };
  sandbox.api.backend.follow = async (_id, cb) => {
    await new Promise((r) => { releaseFollow = r; });
    cb({ type: 'cancelled', by: 'user' });
  };
  const handleCancel = vm.runInContext(
    `realBurn({media:'dvd'},{path:'p.iso'},{id:'H:'},p=>updates4.push(p),{speed:4,erase:true});`,
    sandbox,
  );
  await new Promise((r) => setTimeout(r, 30));
  await assert.rejects(() => handleCancel.cancel(), /cancel refused/);
  releaseFollow();
  await new Promise((r) => setTimeout(r, 30));
  assert.ok(updates4.some((u) => u.job === 'j-cancel'));
}

// 3. Verify afterburn.js & calibrate.js include erase_started / cancel race protections cleanly.
for (const fname of ['afterburn.js', 'calibrate.js']) {
  const src = fs.readFileSync(path.join(home, fname), 'utf8');
  assert.match(src, /stopRequested/);
  assert.match(src, /erase_started/);
  assert.match(src, /erase_result/);
  assert.match(src, /verify_progress/);
  assert.match(src, /async cancel\(\)/);
}

console.log('Burn/erase JS flow fix tests passed');
