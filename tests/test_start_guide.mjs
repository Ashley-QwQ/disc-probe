// The start guide's words and rules, without a browser or a drive: what is said before a first disc, how
// progress is read from what is on disk (never from what the page believes), and what is said when no
// picture shows.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {firstDisc, threeDiscs, disShortcut, journey, troubleChecks, troubleNote, stepAdvice, adviceHTML, afterBurn, calibrationBudget} from '../discprobe/web/home/guidance.mjs';

const both = (p) => [p.zh, p.en];
const step = (id, done, extra = {}) => ({id, done, ...extra});
const ready = [step('packages', true), step('drive', true, {detail: 'H:'})];
const rows = (g) => Object.fromEntries(g.rows.map(r => [r.id, r]));

// 1. the discs in order, both languages, in plain words: a measured DVD goes straight to the picture and its
//    check disc is for a picture that comes out bent; a CD is always checked first
const first = threeDiscs({media: 'dvd', steps: ready}, 'dvd');
assert.deepEqual(first.steps.map(s => [s.id, !!s.optional]), [['measure', false], ['picture', false], ['check', true]]);
const kinds = ['dvd', 'cd', 'bd'], allSteps = kinds.flatMap(m => threeDiscs({}, m).steps);
for (const m of ['cd', 'bd']) assert.deepEqual(threeDiscs({}, m).steps.map(s => [s.id, !!s.optional]), [['measure', false], ['check', false], ['picture', false]]);
assert.match(firstDisc.title('dvd').zh, /最少用两张光盘/); assert.match(firstDisc.title('dvd').en, /two discs/);
assert.match(firstDisc.title('cd').zh, /三张光盘/); assert.match(firstDisc.title('cd').en, /three discs/);
assert.match(firstDisc.why('dvd').zh, /不用拍照.*下一张就刻你的图/); assert.match(firstDisc.why('dvd').en, /no photos needed.*next one gets your picture/);
assert.match(first.steps[2].title.zh, /图歪了/); assert.match(first.steps[2].title.en, /bent/);
assert.match(firstDisc.need('cd').zh, /四张空白 CD-R/); assert.match(firstDisc.need('dvd').en, /four blank DVD-R/); assert.match(firstDisc.need('bd').zh, /不确定/);
const said = [firstDisc.after, ...kinds.flatMap(m => [firstDisc.title(m), firstDisc.why(m), firstDisc.need(m)]), ...allSteps.flatMap(s => [s.title, s.time, s.body, s.go])];
for (const p of said) { assert.ok(p.zh && p.en); assert.doesNotMatch(p.zh + p.en, /衍射|几何|沿轨|标定|diffraction|geometry|along-track|calibrat/i); }
for (const s of allSteps.filter(s => s.id === 'check')) {
  assert.match(s.body.zh, /重拍.*不用重刻/); assert.match(s.body.en, /retake.*disc is still good/);
}
assert.match(disShortcut.button.zh, /^导入/); assert.match(disShortcut.button.en, /^Import/);

// 2. no stale or contradictory disc counts anywhere in the page files this guide covers
//    ("至少两张不同角度" is the two-photo rule for photo L, not a disc count)
const home = new URL('../discprobe/web/home/', import.meta.url);
for (const f of ['guidance.mjs', 'newplan.js', 'preview.js', 'calibrate.js', 'guide.js']) {
  const text = readFileSync(new URL(f, home), 'utf8');
  assert.doesNotMatch(text, /至少 ?[23] 张同批|至少两张(?!不同角度)|at least [23] blanks|at least two blanks|maybe three|可能三张|可能 3 张/, f);
  assert.doesNotMatch(text, /网页拍照标定还没做好|Web photo calibration is not ready|CD photo calibration is not ready/, f);
}
for (const l of ['zh', 'en']) {
  assert.match(calibrationBudget('dvd')[l], l === 'zh' ? /4 张同批.*只用 2 张/ : /4 blanks from one batch.*you use 2/);
  assert.match(calibrationBudget('cd')[l], l === 'zh' ? /同批.*3 张.*偏差大.*第 4 张/ : /3 blanks.*one batch.*4 if alignment/);
}

// 3. progress comes from disk results; what the program cannot see is "unknown", never "done"
const g0 = journey({media: 'dvd', steps: [...ready, step('random_disc', false, {detail: 'not made yet'}), step('timing', false), step('geo', false), step('photo_l', false), step('picture_iso', false), step('burn', false)]});
assert.deepEqual(g0.rows.map(r => r.id), ['ready', 'disc1', 'timing', 'geo', 'check', 'picture', 'burn']);
assert.equal(g0.current, 'disc1'); assert.equal(rows(g0).disc1.now, true);
assert.equal(g0.milestone.reached, false);
for (const id of ['check', 'burn']) assert.equal(rows(g0)[id].status, 'unknown', id);             // only the person can tell
assert.equal(rows(g0).burn.human, true);
// a measurement file that exists is not a disc that was burned
const g1 = journey({media: 'dvd', steps: [...ready, step('random_disc', false, {detail: 'iso/random.iso written; burn it'})]});
assert.equal(rows(g1).disc1.status, 'unknown'); assert.match(rows(g1).disc1.unknown.zh, /还不知道/);
// a result that cannot be used is a problem with the same words the calibration page uses, not a quiet "todo"
const g2 = journey({media: 'dvd', steps: [...ready, step('random_disc', true), step('timing', false, {verdict: 'too_noisy'}), step('geo', false)]});
assert.equal(rows(g2).timing.status, 'problem'); assert.equal(g2.current, 'timing');
assert.match(rows(g2).timing.unknown.zh, /保留这张测量盘/);
// everything measured and a picture file made: ready to burn the first picture, and nothing claims it was burned or seen
const done = [...ready, step('random_disc', true), step('timing', true, {verdict: 'good'}), step('geo', true, {verdict: 'good'}), step('picture_iso', true, {detail: 'iso/picture.iso'}), step('burn', false)];
const g3 = journey({media: 'dvd', steps: done});
assert.equal(g3.milestone.reached, true); assert.match(g3.milestone.words.zh, /可以刻第一张成品/);
assert.equal(rows(g3).burn.status, 'unknown'); assert.equal(g3.current, 'burn');
assert.ok(!g3.rows.some(r => r.status === 'done' && r.human));
// a CD is not ready for a clean first picture without its constant: the words say so, and the check row stays in the way
const g4 = journey({media: 'cd', steps: done});
assert.match(g4.milestone.words.zh, /沿轨常数还没确认/); assert.equal(g4.current, 'check');
// no state at all (the service did not answer): nothing is ticked
const g5 = journey({});
assert.equal(g5.offline, true); assert.ok(g5.rows.every(r => r.status === 'unknown')); assert.equal(g5.milestone.reached, false);
// every row in both languages, with a next action when it is not done
for (const g of [g0, g1, g2, g3, g4, g5]) for (const r of g.rows) {
  for (const t of both(r.title)) assert.ok(t.length > 1);
  if (r.status !== 'done') assert.ok(r.next?.label?.zh && r.next?.label?.en, r.id);
}

// the three discs: only what is on disk is ticked, one disc is "now", and the button does that disc
const now = (g) => g.steps.find(s => s.now)?.id, ticked = (g) => g.steps.filter(s => s.done).map(s => s.id);
const measured = done.filter(s => s.id !== 'picture_iso');
for (const [state, media, extra, at, ticks, kind] of [
  [first, null, null, 'measure', [], 'measure'],
  [{steps: measured}, 'dvd', {}, 'picture', ['measure'], 'picture'],                     // no photos needed to go on
  [{steps: measured}, 'dvd', {photographed: true}, 'picture', ['measure', 'check'], 'picture'],
  [{steps: measured}, 'cd', {}, 'check', ['measure'], 'check'],
  [{steps: done}, 'dvd', {}, 'picture', ['measure'], 'picture'],                         // a picture file is not a burned disc
  [{steps: measured}, 'cd', {photographed: true}, 'picture', ['measure', 'check'], 'picture'],
  [{steps: measured}, 'bd', {}, 'picture', ['measure'], 'picture'],                      // no Blu-ray check disc on the page
  [{steps: ready}, 'dvd', {photographed: true}, 'measure', [], 'measure'],
]) {
  const g = media ? threeDiscs(state, media, extra) : state;
  assert.equal(now(g), at); assert.deepEqual(ticked(g), ticks); assert.equal(g.next.kind, kind); assert.equal(g.stop, null);
  assert.equal(g.next.label, g.steps.find(s => s.now).go);
}
// an imported measurement, or one whose disc image was cleaned up, does not ask for another measurement disc
assert.equal(threeDiscs({steps: [...ready, step('random_disc', false), step('timing', false), step('geo', true)]}, 'dvd').next.kind, 'picture');
const noDrive = threeDiscs({steps: [step('packages', true), step('drive', false)]}, 'dvd');
assert.match(noDrive.stop.zh, /没有找到光驱/); assert.equal(noDrive.next.kind, 'refresh');
const offline = threeDiscs();
assert.equal(now(offline), undefined); assert.deepEqual(ticked(offline), []); assert.equal(offline.next.kind, 'refresh');
const noisy = threeDiscs({steps: [...ready, step('random_disc', true), step('timing', false, {verdict: 'too_noisy'})]}, 'dvd');
assert.match(noisy.steps[0].problem.zh, /保留这张测量盘/); assert.equal(noisy.next.kind, 'measure'); assert.match(noisy.next.label.zh, /重新测量/);

// 4. when nothing shows: the light, then the burn report, then the geometry; another disc only with its reason
assert.deepEqual(troubleChecks.map(c => c.id), ['light', 'burn', 'geo']);
assert.equal(troubleChecks[0].reburn, null);
for (const c of troubleChecks.slice(1)) for (const t of both(c.reburn)) assert.match(t, /原因|因为|because|why/i);
assert.match(troubleNote.zh, /先别急着再刻/); assert.match(troubleNote.en, /Hold off on burning another disc/);
assert.match(afterBurn[1].zh, /先别再刻/); assert.match(afterBurn[1].en, /Hold off on burning/);
assert.match(afterBurn[1].zh, /光照和报告都正常、线仍扭曲，才用另一张/); assert.match(afterBurn[1].en, /Only if lighting and the report are fine and lines still twist/);

// 5. Waits and self-explanatory phases need no extra instructions.
for (const ph of ['inspect', 'prepare', 'random', 'burn', 'burning', 'checking', 'timing', 'geo', 'saving', 'review', 'saved', 'photo']) {
  assert.equal(stepAdvice(ph), null, ph);
  for (const lang of ['zh','en']) assert.equal(adviceHTML(ph, lang), '');
}
for (const lang of ['zh','en']) {
  const retry = adviceHTML('review', lang, {good:false});
  assert.doesNotMatch(retry, /还不知道|Not known yet/);
  assert.match(retry, lang === 'zh' ? /先别用这次结果刻图.*不用重刻/ : /Don’t use this result.*No new burn/);
  assert.equal(adviceHTML('review', lang, {good:false, replace:true}), '');
  assert.equal(adviceHTML('saved', lang, {photoTaken:true, onward:true}), '');
  assert.match(adviceHTML('saved', lang, {photoTaken:true}), lang === 'zh' ? /重新生成.*照片修正/ : /new burn file.*correction/);
}

// 6. the sheet is still pictures and words: no animation, no media switch; its buttons are verb + object
const guide = readFileSync(new URL('guide.js', home), 'utf8');
assert.doesNotMatch(guide, /webgl|getContext|requestAnimationFrame|setTimeout|data-media/i);
for (const label of ['关闭引导', '返回引导', '搜索帮助', '打开引导', '看看怎么刻']) assert.ok(guide.includes(label), label);
// 7. a wait that has no measure of its own does not fill over a guessed time (the disc check)
const calibrate = readFileSync(new URL('calibrate.js', home), 'utf8');
assert.ok(!/CHECK_MS|checkTimer/.test(calibrate), 'the disc check bar is not a timer');
assert.match(calibrate, /读取中/);
console.log('Start guide tests passed');
