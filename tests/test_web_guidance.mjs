import assert from 'node:assert/strict';
import {measurementRecovery, calibrationBudget, cdPhoto, afterBurn, budgetHTML, jobFailureText, recoveryAction, recoveryCommands, remeasure, stopReason, skipRadiiBands, skipRadiiLabel} from '../discprobe/web/home/guidance.mjs';
for (const lang of ['zh','en']) {
  const verdicts = ['good','usable','too_noisy','drive_changed','narrow_span','stopped_early','unknown'];
  for (const verdict of verdicts) {
    const result = {geo:{path:'results/test',verdict,measurement:{span_mm:[28,48]}}};
    const body = measurementRecovery(result)[lang];
    assert.ok(body.length > 8);
    assert.doesNotMatch(body, /--|timing|geo|disexport/);
    assert.equal(recoveryAction(result).id, ({good:'save',usable:'save'})[verdict] || 'measure');
  }
  // one statement of the disc count for both: disc 3 is the goal, disc 4 when the error is large
  for (const media of ['cd','dvd']) assert.match(budgetHTML(media,lang), lang === 'zh' ? /<ul><li>目标是第 3 张盘出成品；误差大时第 4 张。这是目标，不是保证。/ : /<ul><li>The goal is the finished picture on disc 3, or disc 4 if the error is large\. A goal, not a promise\./);
  assert.doesNotMatch(budgetHTML('dvd',lang), /至少 ?[23] 张|至少两张|at least [23] blanks|at least two/i);
  assert.doesNotMatch(budgetHTML('cd',lang), /至少 ?[23] 张|at least [23] blanks/i);
  assert.match(budgetHTML('dvd',lang), /<details><summary>/);
  assert.doesNotMatch(budgetHTML('dvd',lang), /<details open/);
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
  assert.match(measurementRecovery(previous).en, /untried 7056/);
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
assert.match(measurementRecovery(variable).zh, /轨距.*修正.*自动/);
assert.match(measurementRecovery(variable).en, /automatically/);
assert.match(recoveryCommands(variable,{drive:'SIM',media:'dvd',sectors:2295104}), /--correction.*correction.json/);
const partial = {geo:{verdict:'stopped_early',measurement:{completion_status:'candidates_exhausted',
  coverage:{measured_intervals_mm:[[40.5,44.6]]}}}};
assert.match(measurementRecovery(partial).zh, /40.5.*44.6.*外推/);
assert.equal(recoveryAction(partial).id,'measure');
const unsteady = stopReason("the drive's speed is not steady (63.50 ms a turn at 26 mm, 40.10 ms at 56 mm): the two periods differ and are not a whole number of turns apart");
assert.equal(unsteady.zh, '光驱在内圈和外圈测到的每圈时间对不上，也不是整圈的倍数，说明这次测量时转速在变。可以再测一次；如果每次都这样，这台光驱这次没法用来测几何。');
assert.ok(!/难读|避开/.test(unsteady.zh), 'no guessed cause');
assert.equal(unsteady.en, 'The time per turn near the centre and near the edge does not match, and is not a whole multiple either, so the drive was changing speed during this run. Measure again; if it happens every time, this drive cannot measure the geometry for now.');
for (const r of ['the burn did not finish','no disc is ready in the drive','cancelled during geo','the preset was not written'])
  for (const lang of ['zh','en']) assert.ok(!/[a-z_]{4,} [a-z]{3,} [a-z]{3,}/.test(stopReason(r)[lang]) || lang === 'en', r);
console.log('Bilingual recovery, budget and failed-job tests passed');

// N08: a CD burned by a command outside the page has no confirmation bar to hold
{
  const { adviceHTML: advice } = await import('../discprobe/web/home/guidance.mjs');
  assert.match(advice('burn', 'en', {}), /hold the confirmation/);
  assert.doesNotMatch(advice('burn', 'en', {external: true}), /hold the confirmation/);
  assert.match(advice('burn', 'en', {external: true}), /PowerShell/);
  assert.match(advice('burn', 'zh', {external: true}), /检测刻好的盘/);
}

// a failed job: the reason ("Stopped: ...") comes before the advice, not the advice alone
assert.equal(jobFailureText(['Reading drive information', 'Stopped: READ CAPACITY timed out after 4s.', 'Diagnostics: results/info-E-1/diagnostics.zip',
  'Next: Save and inspect these logs first.']), 'Stopped: READ CAPACITY timed out after 4s. Next: Save and inspect these logs first.');
assert.equal(jobFailureText(['已停止：读取超时', '诊断包：x.zip', '下一步：先保存日志']), '已停止：读取超时 下一步：先保存日志');
assert.equal(jobFailureText(['Stopped: no advice follows']), 'Stopped: no advice follows');
assert.equal(jobFailureText(['first', 'only the last line']), 'only the last line');
assert.equal(jobFailureText([]), '');
