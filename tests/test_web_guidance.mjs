import assert from 'node:assert/strict';
import {test} from 'node:test';
import {measureAround, measurementRecovery, calibrationBudget, cdPhoto, afterBurn, budgetHTML, jobFailureText, recoveryAction, recoveryCommands, remeasure, stopReason, skipRadiiBands, skipRadiiLabel} from '../discprobe/web/home/guidance.mjs';
for (const lang of ['zh','en']) {
  const verdicts = ['good','usable','too_noisy','drive_changed','narrow_span','stopped_early','unknown'];
  for (const verdict of verdicts) {
    const result = {geo:{path:'results/test',verdict,measurement:{span_mm:[28,48]}}};
    const body = measurementRecovery(result)[lang];
    assert.ok(body.length > 8);
    assert.doesNotMatch(body, /--|timing|geo|disexport/);
    assert.equal(recoveryAction(result).id, ({good:'save',usable:'save'})[verdict] || 'measure');
  }
  for (const media of ['cd','dvd']) {
    const budget = budgetHTML(media,lang);
    assert.ok(budget.includes(calibrationBudget(media)[lang]));
    assert.match(budget, media === 'dvd' ? (lang === 'zh' ? /4 张同批空白盘.*只用 2 张/ : /4 blanks from one batch.*you use 2/)
      : lang === 'zh' ? /同批空白盘约 3 张.*第 4 张/ : /3 blanks from one batch.*4 if/);
    assert.doesNotMatch(budget, /至少 ?[23] 张|at least [23] blanks|<li>|README|分钟|minutes/i);
  }
  assert.match(budgetHTML('dvd',lang), lang === 'zh' ? /约 1 小时/ : /about an hour/);
  assert.match(budgetHTML('bd',lang), lang === 'zh' ? /未知/ : /unknown/);
  assert.match(cdPhoto[lang], /DIS|DiscImageStudio/);
  assert.equal(afterBurn.length,3);
}
for (const span of [undefined, [48,28], [0,48], [28,59], [28,NaN]]) {
  assert.equal(recoveryAction({geo:{verdict:'narrow_span',path:'x',measurement:{span_mm:span}}}).id,'measure');
}
assert.equal(recoveryAction({geo:{verdict:'narrow_span',path:'x',measurement:{span_mm:[28,48]}}}).id,'measure');
assert.equal(recoveryAction({geo:{measurement:{stopped:'medium error'}}}).id,'blank');
assert.equal(recoveryAction({timing:{verdict:'good',measurement:{rotation:'CLV'}}}).id,'measure');
assert.equal(recoveryAction({geo:{verdict:'future_verdict'}}).id,'measure');
const refused = {calibratedOk:false, geo:{verdict:'good', path:'results/test', measurement:{}}};
assert.equal(recoveryAction(refused).id,'measure');
assert.doesNotMatch(measurementRecovery(refused).en, /usable|ready to save/i);
refused.geo.measurement = {can_resume:true, missing_mm:[[36.883,40.429],[47.131,49.566]]};
assert.equal(recoveryAction(refused).id,'coverage');
assert.match(measurementRecovery(refused).en, /36\.88–40\.43 mm.*47\.13–49\.57 mm/);
assert.deepEqual(skipRadiiBands({span_mm:[26,57], missing_mm:[[49.22,49.61],[39,39.6],[40.55,41],[26,27],[54,57],[42,48],null]}),
  [[38.5,41.5],[48.7,50.2]]);
assert.deepEqual(skipRadiiBands({missing_mm:[[39,39.6],[49.2,49.6]], skipped_mm:[[39,39.6]]}), []);
const repeated = {calibratedOk:false, geo:{path:'results/test', verdict:'stopped_early', measurement:{
  missing_mm:[[39,39.6],[49.2,49.6]], span_mm:[26,57], can_resume:true, retry_kind:'rung',
}}};
assert.equal(recoveryAction(repeated).id, 'coverage');
assert.deepEqual(recoveryAction(repeated, {skipSupported:true}), {
  id:'skip', label:skipRadiiLabel, bands:[[38.5,40.1],[48.7,50.1]],
});
repeated.geo.measurement.can_resume = false;
assert.equal(recoveryAction(repeated, {skipSupported:true}).id, 'skip');
assert.doesNotMatch(measurementRecovery({verdict:'stopped_early'}).en, /details|skip|leave.*out/i);
assert.doesNotMatch(measurementRecovery({verdict:'stopped_early'}).zh, /详情|跳过|避开/);
for (const rotation of ['CAV','CLV','unknown']) {
  const calls=[];
  await remeasure(async (action,args)=>{calls.push({action,args});return {verdict:'good',measurement:{rotation}};});
  assert.deepEqual(calls, rotation === 'CAV' ? [{action:'timing',args:{}},{action:'geo',args:{speed:'keep'}}] : [{action:'timing',args:{}}]);
}
for (const verdict of ['unknown','too_noisy','stopped_early']) {
  const calls=[];
  await remeasure(async action=>{calls.push(action);return {verdict,measurement:{rotation:'CAV'}};});
  assert.deepEqual(calls,['timing']);
}
await assert.rejects(remeasure(async()=>{throw new Error('cancelled');}),/cancelled/);
assert.match(recoveryCommands({geo:{verdict:'narrow_span',path:'results/test',measurement:{span_mm:[28,48]}}},{drive:'H:',media:'cd',sectors:300000}), /--r-min START --r-max END/);
// The server's saved speed history drives both copy and execution, including after reload.
for (const media of ['cd','dvd','bd']) {
  const previous = {timing:{verdict:'too_noisy',measurement:{rotation:'CLV',speed_advice:{media,next_speed:'7056',exhausted:false,all_clv:false}}}};
  assert.match(measurementRecovery(previous).en, /Retry this disc at 7056 kB\/s/);
  const calls=[];
  await remeasure(async (action,args)=>{calls.push({action,args});return {verdict:'too_noisy',measurement:{rotation:'CLV'}};},previous);
  assert.deepEqual(calls,[{action:'timing',args:{speed:7056}}]);
  assert.match(recoveryCommands(previous,{drive:'E:',media,sectors:359849}),/timing.*--speed 7056/);
  Object.assign(previous.timing.measurement.speed_advice,{next_speed:null,exhausted:true,all_clv:true});
  assert.equal(recoveryAction(previous).id,'drive');
  assert.match(measurementRecovery(previous).en,/every speed tried/);
  assert.match(measurementRecovery(previous).zh,/恒定线速度/);
  await remeasure(async ()=>{throw new Error('must not repeat an exhausted speed');},previous);
  const commands=recoveryCommands(previous,{drive:'E:',media,sectors:359849});
  assert.doesNotMatch(commands,/ timing |SPEED|null|undefined/);
  if (media === 'bd') assert.match(commands,/geo.*--media bd.*--bd-zones 25/);
}
// A failed job must still carry its saved result to the calibration page.
globalThis.location = {search:''};
globalThis.EventSource = class {addEventListener(){} close(){}};
globalThis.fetch = async () => ({ok:true,json:async()=>({events:[],exit:1,result:{ok:false,timing:{verdict:'too_noisy'}}})});
const api = await import('../discprobe/web/home/api.js');
await assert.rejects(api.follow('test'), error => error.result?.timing.verdict === 'too_noisy');
// calibrate's stop reasons in words: a burn that wrote is never offered as reusable, one that did not is
assert.match(stopReason('the burn did not finish', {burnStarted:true}).zh, /不能再用/);
assert.match(stopReason('the burn did not finish', {burnStarted:false}).en, /untouched/);
assert.doesNotMatch(stopReason('the burn did not finish', {burnStarted:false}).zh, /不能再用/);
assert.match(stopReason('no disc is ready in the drive').zh, /没有准备好的盘/);
assert.match(stopReason("the disc's maker code is ABC, not RITEKF1").en, /ABC.*RITEKF1/);
assert.match(stopReason('the disc is a cd disc, not dvd').zh, /CD.*DVD/);
assert.match(stopReason('the timing measurement was not usable (too_noisy)').zh, /转速检查没通过/);
assert.equal(stopReason('something new').en, 'something new');
const variable = {geo:{path:'results/geo-test',verdict:'good',measurement:{
  completion_status:'target_reached',correction:'correction.json',span_mm:[24.5,57.9]}}};
assert.match(measurementRecovery(variable).zh, /轨距.*自动修正/);
assert.match(measurementRecovery(variable).en, /automatically/);
assert.match(recoveryCommands(variable,{drive:'SIM',media:'dvd',sectors:2295104}), /--correction.*correction.json/);
const partial = {geo:{verdict:'stopped_early',measurement:{completion_status:'candidates_exhausted',
  coverage:{measured_intervals_mm:[[40.5,44.6]]}}}};
assert.match(measurementRecovery(partial).zh, /40.5.*44.6.*范围外靠估算/);
assert.equal(recoveryAction(partial).id,'measure');
const unsteady = stopReason("the drive's speed is not steady (63.50 ms a turn at 26 mm, 40.10 ms at 56 mm): the two periods differ and are not a whole number of turns apart");
assert.match(unsteady.zh, /内外圈转速不一致.*原盘重测.*换光驱/);
assert.ok(!/难读|避开/.test(unsteady.zh), 'no guessed cause');
assert.match(unsteady.en, /Rotation varied.*same disc.*change drives/);
for (const r of ['the burn did not finish','no disc is ready in the drive','cancelled during geo','the preset was not written'])
  for (const lang of ['zh','en']) assert.ok(!/[a-z_]{4,} [a-z]{3,} [a-z]{3,}/.test(stopReason(r)[lang]) || lang === 'en', r);
console.log('Bilingual recovery, budget and failed-job tests passed');

// The CD command and tray instructions live in the burn page, not a second advice block.
for (const lang of ['zh', 'en']) {
  const {adviceHTML} = await import('../discprobe/web/home/guidance.mjs');
  assert.equal(adviceHTML('burn', lang), '');
  assert.equal(adviceHTML('burn', lang, {external:true}), '');
}

// a failed job: the reason ("Stopped: ...") comes before the advice, not the advice alone
assert.equal(jobFailureText(['Reading drive information', 'Stopped: READ CAPACITY timed out after 4s.', 'Diagnostics: results/info-E-1/diagnostics.zip',
  'Next: Save and inspect these logs first.']), 'Stopped: READ CAPACITY timed out after 4s. Next: Save and inspect these logs first.');
assert.equal(jobFailureText(['已停止：读取超时', '诊断包：x.zip', '下一步：先保存日志']), '已停止：读取超时 下一步：先保存日志');
assert.equal(jobFailureText(['Stopped: no advice follows']), 'Stopped: no advice follows');
assert.equal(jobFailureText(['first', 'only the last line']), 'only the last line');
assert.equal(jobFailureText([]), '');

test('a measurement disc with a few unreadable spots can be measured around them; other failures cannot', () => {
  const spot = (radius_mm, lba) => ({lba, radius_mm, kind:'unreadable'});
  const check = (failures, more = {}) => ({status:'completed', ok:96 - failures.length, differing:0, unreadable:failures.length, untested:0, failures, ...more});
  const total = 2252512;
  assert.deepEqual(measureAround(check([spot(40.1, 960000), spot(52.2, 1800000)]), total), {bands:[[39.5, 40.7], [51.6, 52.8]]});
  // neighbouring spots share one band; the very start and end need none
  assert.equal(measureAround(check([spot(40.1, 960000), spot(40.5, 985000)]), total).bands.length, 1);
  assert.deepEqual(measureAround(check([spot(24.05, 100), spot(57.4, 2252000)]), total), {bands:[]});
  for (const v of [undefined, check([]), check([spot(40, 960000)], {differing:1}), check([spot(40, 960000)], {untested:3}),
    check([spot(40, 960000)], {status:'cancelled'}), check([{lba:1}]), check([1, 2, 3, 4, 5, 6].map(i => spot(30 + i * 3, i * 200000)))])
    assert.equal(measureAround(v, total), null);
});

// A whole run whose repeat reads disagree (Mistyk, 2026-12-26): called noisy, and the help request carries the figures.
{
  const {measurementNumbers, recoveryKind: kindOf} = await import('../discprobe/web/home/guidance.mjs');
  const geo = {path:'results/geo-sr0-20261227-013505', verdict:'too_noisy', measurement:{completion_status:'target_reached', points:Array(64).fill({}),
    span_mm:[24.49, 57.25], missing_mm:[], retry_kind:'geo', correction_validation:{repeat_cv_rms_deg:.7512, independent_rms_deg:.66, independent_checks:17}}};
  assert.equal(kindOf({geo}), 'too_noisy');
  assert.match(measurementRecovery({geo}).en, /too noisy/);
  assert.equal(measurementNumbers(geo), 'verdict=too_noisy, status=target_reached, points=64, span_mm=24.49-57.25, repeat_cv_deg=0.751, check_rms_deg=0.66, checks=17');
  assert.equal(measurementNumbers(undefined), null);
}
