// "Cores to use": the choice kept in the browser and the jobs it is sent with. No server and no devices.
import {beforeEach, test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {handshake} from '../discprobe/web/home/handshake.mjs';
import {coresChoice, coresEntry, coresRange, coresWords, setCores, withCores} from '../discprobe/web/home/cores.mjs';

const manifest = JSON.parse(readFileSync(new URL('../discprobe/web/gui.json', import.meta.url)));
const capabilities = [...manifest.required_capabilities, ...manifest.optional_capabilities];
const stored = new Map();
globalThis.localStorage = {getItem:k => stored.get(k) ?? null, setItem:(k, v) => stored.set(k, v), removeItem:k => stored.delete(k)};
async function core(payload) {
  const doc = {documentElement:{dataset:{lang:'zh'}}, createElement:() => ({}), head:{append(){}}, querySelectorAll:() => [], body:{}};
  await handshake(doc, async path => ({ok:true, json:async () => path === '/gui.json' ? manifest : {api_version:'1.6', capabilities, ...payload}}),
    {protocol:'http:', search:''});
}
const photo = {action:'photo', media:'dvd', args:{run:'r'}};
beforeEach(() => stored.clear());

test('automatic sends nothing; a number goes beside args, and back to automatic removes it', async () => {
  await core({job_cores:{max:12, photo:4, image:6}});
  assert.equal(withCores(photo), photo);
  setCores(8);
  assert.deepEqual(withCores(photo), {...photo, cores:8});
  assert.deepEqual(withCores({action:'image', media:'cd', args:{}}), {action:'image', media:'cd', args:{}, cores:8});
  setCores(null);
  assert.equal(stored.size, 0);
  assert.equal(withCores(photo), photo);
});
test('jobs that write a disc never carry the number', async () => {
  await core({job_cores:{max:12, photo:4, image:6}});
  setCores(8);
  for (const action of ['burn', 'erase', 'calibrate', 'geo', 'starter-check', 'unknown']) {
    const payload = {action, args:{}};
    assert.equal(withCores(payload), payload, action);
  }
});
test('a number from a bigger computer is kept within this one; a broken value is automatic', async () => {
  await core({job_cores:{max:4, photo:4, image:4}});
  stored.set('dp-cores', '32'); assert.equal(coresChoice(), 4);
  for (const bad of ['0', '-2', '2.5', 'many', '']) { stored.set('dp-cores', bad); assert.equal(coresChoice(), null, bad); }
});
test('an older core or a single core shows nothing and sends nothing', async () => {
  stored.set('dp-cores', '3');
  for (const payload of [{capabilities:capabilities.filter(c => c !== 'job-cores')}, {job_cores:{max:1, photo:1, image:1}}, {}]) {
    await core(payload);
    assert.equal(coresRange(), null);
    assert.equal(withCores(photo), photo);
    assert.equal(coresEntry('zh', () => {}), null);
  }
});
test('words: no promise of several times faster, and the limit of photo reading is said', () => {
  const range = {max:12, photo:4, image:6};
  assert.equal(coresWords('zh', null, range).value, '自动（推荐）');
  assert.match(coresWords('zh', null, range).note, /读照片用 4 个，生成刻录文件用 6 个/);
  assert.match(coresWords('zh', 8, range).note, /6 个以上，基本不再变快/);
  assert.doesNotMatch(coresWords('zh', 5, range).note, /基本不再变快/);
  assert.match(coresWords('en', 8, range).note, /hardly gets faster above 6/);
  assert.match(coresWords('zh', 8, range).next, /下一次开始/);
  assert.equal(coresWords('en', 8, range).entry, 'Cores: 8');
});
test('every place that posts a job to /api/run passes the number on', () => {
  const read = name => readFileSync(new URL(`../discprobe/web/home/${name}`, import.meta.url), 'utf8');
  assert.match(read('api.js'), /request\('\/api\/run', withCores\(payload\)\)/);
  assert.match(read('design/holo-panel.mjs'), /path === '\/api\/run' \? withCores\(payload\)/);
  for (const action of ['image', 'gratingcard', 'checkdisc'])
    assert.match(read('design.js'), new RegExp(`JSON\\.stringify\\(withCores\\(\\{ action: "${action}"`), action);
});
