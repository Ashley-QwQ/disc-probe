// "Break up the check disc's rings": off unless ticked, DVD only, and only with a core that takes it.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {handshake} from '../discprobe/web/home/handshake.mjs';
import {paintRings, ringsArgs, ringsHTML, setRings} from '../discprobe/web/home/checksafe.mjs';

const manifest = JSON.parse(readFileSync(new URL('../discprobe/web/gui.json', import.meta.url)));
const all = [...manifest.required_capabilities, ...manifest.optional_capabilities];
async function core(capabilities) {
  const doc = {documentElement:{dataset:{lang:'zh'}}, createElement:() => ({}), head:{append(){}}, querySelectorAll:() => [], body:{}};
  await handshake(doc, async path => ({ok:true, json:async () => path === '/gui.json' ? manifest : {api_version:'1.18', capabilities}}),
    {protocol:'http:', search:''});
}

test('nothing is sent until it is ticked, and never for a CD', async () => {
  await core(all);
  assert.deepEqual(ringsArgs('dvd'), {});
  assert.doesNotMatch(ringsHTML('zh'), /checked/);
  setRings(true);
  assert.deepEqual(ringsArgs('dvd'), {dsv_safe:true});
  assert.match(ringsHTML('en'), /data-check-safe checked/);
  assert.deepEqual(ringsArgs('cd'), {});
  assert.equal(ringsHTML('en', 'cd'), '');
});
test('an older core never sees the option, even if it was ticked', async () => {
  await core(all.filter(name => name !== 'checkdisc-dsv-safe'));
  setRings(true);
  assert.deepEqual(ringsArgs('dvd'), {});
  assert.equal(ringsHTML('zh'), '');
  const host = {hidden:false, dataset:{}};
  paintRings(host, true, 'zh');
  assert.equal(host.hidden, true);
});
