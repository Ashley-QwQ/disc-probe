import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {matches,notice,resultText,safeGithub,receive,hint,sameRingCode,listRingCodes,ringCodeResults,
  suggestRingCodes,ringCodeText,ringHint} from '../discprobe/web/home/community.mjs';
const feed=JSON.parse(readFileSync(new URL('../news/community.json',import.meta.url),'utf8'));
for(const bad of ['http://github.com/a','https://github.com.evil.test/a','https://user@github.com/a','javascript:alert(1)','https://github.com/a?b=1','https://github.com/\\evil']) assert.equal(safeGithub(bad),false);
assert.equal(safeGithub('https://github.com/a/b#comment-1'),true);
const a=structuredClone(feed.entries.find(e=>e.media==='dvd'&&e.result!=='failed'));
const b=structuredClone(a); b.id='MID'; a.id='CAP';
a.disc.mid=null; a.disc.capacity_sectors=999; a.also=[];
b.disc.mid='EXACT'; b.disc.capacity_sectors=123; b.also=[];
assert.deepEqual(matches([a,b],{media:'dvd',mid:'exact',sectors:999}).map(e=>e.id),['MID','CAP']);
b.result='failed'; assert.equal(matches([b],{mid:'EXACT'}).length,0);
assert.equal(matches([b],{mid:'EXACT',includeFailed:true}).length,1);
assert.match(resultText('failed'),/有人用这组失败了/);
assert.match(notice(a),/不是 DP 测的.*没有实测范围.*这批盘还没确认/);
assert.equal(hint([a],{sectors:123}),null);
assert.equal(hint([a],{sectors:999}).rows.length,1);
assert.match(hint([a],{sectors:999}).text,/容量相同.*不一定是同一种盘/);
{ const c=structuredClone(b); c.result='worked'; c.disc.capacity_sectors=999;
  const both=hint([a,c],{media:'dvd',mid:'exact',sectors:999});
  assert.deepEqual(both.rows.map(e=>e.id),['MID'],'a MID match hides capacity-only matches');
  assert.match(both.text,/同 MID/);
  assert.equal(hint([a,c],{media:'dvd',mid:'other',sectors:999}).rows.length,2,'unknown MID falls back to capacity');
  assert.doesNotMatch(hint([a,c],{media:'dvd',mid:'other',sectors:999}).text,new RegExp(String(a.source.author||'@@none@@')),'several records name no single author'); }
let call;
const got={feed,date:feed.date,count:feed.count,from:'cache'};
assert.equal((await receive({refresh:true,fetcher:async(url,opts)=>{call={url,opts};return new Response(JSON.stringify(got));}})).from,'cache');
assert.equal(call.url,'/api/community?refresh=1'); assert.equal(call.opts.credentials,'omit'); assert.equal(call.opts.method,'GET');
await assert.rejects(receive({fetcher:async()=>new Response('{}')}),/invalid/);
await assert.rejects(receive({fetcher:async()=>new Response('x',{status:500})}),/HTTP 500/);

const cases = JSON.parse(readFileSync(new URL('data/community-ring-codes.json', import.meta.url), 'utf8'));
for (const [left, right, expected] of cases.pairs) {
  assert.equal(sameRingCode(left, right), expected, `${left} / ${right}`);
  assert.equal(sameRingCode(right, left), expected, `${right} / ${left}`);
}
const rows = cases.rows.map(({id, media = 'dvd', result = 'worked', also = [], ...disc}) =>
  ({id, media, result, also, disc})).reverse();
const filters = {media: 'dvd', mid: 'RITEKF1'};
const query = {...filters, ringCode: 'DR5F6O-PW104'};
const ids = entries => entries.map(row => row.id);
assert.deepEqual(Object.fromEntries(Object.entries(ringCodeResults(rows, query)).map(([key, value]) =>
  [key, ids(value)])), cases.groups);
assert.deepEqual(ids(matches(rows, {...query, sectors: 2297888})), ['D-both', 'C-ring', 'J-ring-alias', 'B-unknown']);
assert.deepEqual(ids(matches(rows, {...query, includeFailed: true})).slice(0, 2), ['D-both', 'E-failed']);
for (const {media, mid, code, groups: expected} of cases.tier_queries) {
  const query = {media, mid, ringCode: code};
  const groups = ringCodeResults(rows, query);
  assert.deepEqual(Object.keys(groups), Object.keys(cases.groups));
  assert.deepEqual(Object.fromEntries(Object.entries(groups).filter(([, rows]) => rows.length)
    .map(([key, rows]) => [key, ids(rows)])), expected, code);
  assert.deepEqual(ids(matches(rows, query)), Object.entries(expected)
    .filter(([key]) => key !== 'different_ring').flatMap(([, rows]) => rows), code);
}
for (const ringCode of [undefined, '', ' ']) {
  assert.deepEqual(matches(rows, {...filters, sectors: 2297888, ringCode}),
    cases.legacy.map(id => rows.find(row => row.id === id)));
}
assert.deepEqual(listRingCodes(rows, filters), cases.choices);
for (const [ringCode, expected] of cases.suggestions) {
  assert.deepEqual(suggestRingCodes(rows, {...filters, ringCode}).map(choice => choice.prefix), expected);
}
assert.deepEqual(ringCodeResults(rows, {...filters, ringCode: 'DR5F60-PW104'}).mid_and_ring, []);
assert.match(ringCodeText().different_ring, /几何可能完全不同.*不要用/);
assert.equal(ringCodeText().uncertain_ring, '圈码只对上一部分，可能是同一种，也可能不是。先核对盘上的字，再短测确认。');
assert.match(ringCodeText(false).uncertain_ring, /partly match.*short measurement/);
{ // what the New work slip says for a code (ringHint)
  const base = structuredClone(feed.entries.find(e => e.media === 'dvd' && e.result !== 'failed'));
  const row = (id, ring_code) => ({...structuredClone(base), id, also: [], disc: {...base.disc, mid: 'RITEKF1', ring_code}});
  const all = [row('SAME', 'DR5F6O-PW104'), row('NONE', null), row('OTHER', 'AB1234-XYZ-999')], who = {media: 'dvd', mid: 'RITEKF1'};
  const tiers = ringCodeResults(all, {...who, ringCode: 'DR5F6O-PW104'});
  assert.deepEqual([ids(tiers.mid_and_ring), ids(tiers.mid_without_ring), ids(tiers.different_ring)], [['SAME'], ['NONE'], ['OTHER']]);
  const same = ringHint(all, who, 'DR5F6O-PW104');
  assert.deepEqual(same.lines.map(line => ids(line.rows)), [['SAME']], 'only the matching record is offered with links');
  assert.equal(same.rest.length, 2); assert.match(same.rest[1], /不要用/);
  assert.equal(same.check, ringCodeText().check); assert.equal(same.none, ''); assert.equal(same.fallback, false);
  assert.match(same.lines[0].text, /不是 DP 测的/);
  const near = ringHint(all, who, 'DR5F60-PW104');
  assert.deepEqual(near.suggest, ['DR5F6O-PW104'], 'a lookalike is asked about, not assumed');
  const other = ringHint([all[2]], who, 'DR5F6O-PW104');
  assert.deepEqual([other.lines, other.check, other.fallback], [[], '', false], 'a different ring code is never offered, nor falls back to the MID hint');
  assert.match(other.rest[0], /不要用/);
  const nothing = ringHint([], who, 'DR5F6O-PW104');
  assert.equal(nothing.fallback, true); assert.match(nothing.none, /还没有这个圈码/);
  assert.doesNotMatch(JSON.stringify(ringHint(all, who, 'DR5F6O-PW104', false)), /[\u4e00-\u9fff]/, 'English words only');
}
console.log('community matching, provenance, failed defaults and safe requests passed');
