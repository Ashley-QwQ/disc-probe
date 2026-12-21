// Words and choices for cleared images and for an angle correction that did not pass. No browser, no core.
import assert from 'node:assert/strict';
import test from 'node:test';
globalThis.document ??= {querySelector: () => null};
const home = new URL('../discprobe/web/home/', import.meta.url);
const {cleanupWords, remakeWords, clearedImage, followRemake} = await import(new URL('iso-recipes.mjs', home));
const {recoveryKind, recoveryAction, measurementRecovery, measuredAt, olderInUse} = await import(new URL('guidance.mjs', home));
const {passedOver} = await import(new URL('design/export-rules.mjs', home));
const {explain} = await import(new URL('kit/errors.mjs', home));

test('a cleanup is said in one sentence, and nothing is said when nothing was cleared', () => {
  for (const none of [undefined, null, {}, {count: 0, bytes: 0}]) assert.equal(cleanupWords(none, 'zh'), null);
  assert.equal(cleanupWords({count: 2, bytes: 9.4e9}, 'zh'), '删掉了 2 份旧镜像，腾出 9.4 GB。刻盘记录还在，需要时能重新生成。');
  assert.match(cleanupWords({count: 1, bytes: 4.7e9}, 'en'), /^Removed 1 older image and freed 4\.7 GB\. .* the image can be made again/);
});
test('only iso_cleaned means cleared; a missing file stays a missing file', async () => {
  const backend = error => ({request: async () => { if (error) throw error; return {}; }});
  assert.equal(await clearedImage(backend({status: 404, code: 'iso_cleaned'}), 'x'), 'cleared');
  assert.equal(await clearedImage(backend({status: 404}), 'x'), null);
  assert.equal(await clearedImage(backend(null), 'x'), null);
});
test('a mismatch is an answer with words, any other failure is thrown', async () => {
  const result = {status: 'mismatch', original_core_version: '1.0.0.0', core_version: '1.0.1.0'};
  assert.equal(await followRemake({follow: async () => { throw Object.assign(Error('2'), {result}); }}, 'j'), result);
  await assert.rejects(followRemake({follow: async () => { throw Error('gone'); }}, 'j'), /gone/);
  assert.match(remakeWords('zh').mismatch('1.0.0.0', '1.0.1.0'), /不一样，不能刻（当时是 1\.0\.0\.0 版，现在是 1\.0\.1\.0 版）/);
  assert.doesNotMatch(remakeWords('zh').mismatch('1.0', '1.0'), /版/);
});
test('core messages about cleared images read as cleared, not as a missing file', () => {
  for (const error of [{code: 'iso_cleaned', message: 'x'}, {message: 'The ISO was cleared. Rebuild it to use it again.'},
    {message: 'ISO 文件已清理。再次使用前请先重做镜像。'}, {message: 'The ISO file is missing. Rebuild it before reading the disc again.'}])
    assert.equal(explain(error, 'zh').text, '这份镜像已清理，可以重新生成。');
  assert.match(explain({code: 'iso_recipe_unavailable', message: '镜像配方或它需要的文件缺失或已改变。'}, 'zh').text, /没法照原样重做/);
  assert.match(explain({code: 'iso_recipe_unavailable', message: 'An image already exists at that path.'}, 'zh').text, /已经有另一份镜像/);
});
const geo = (status, validation, can_resume) => ({geo: {path: 'results/geo-E-20261215-100000', verdict: 'stopped_early',
  measurement: {completion_status: status, correction_validation: validation, can_resume, retry_kind: can_resume ? 'rung' : 'geo'}}});
test('an angle correction that did not pass names its reason and the next step', () => {
  const timed = geo('correction_unvalidated', {probe_limit: 'time', independent_checks: 0}, true);
  const failed = geo('correction_unvalidated', {independent_checks: 20}, true);
  const few = geo('correction_incomplete', null, false);
  for (const r of [timed, failed, few]) assert.equal(recoveryKind(r), 'correction');
  assert.match(measurementRecovery(timed).zh, /时间用完了.*接着测/);
  assert.match(measurementRecovery(failed).zh, /没通过检查.*接着测/);
  assert.match(measurementRecovery(few).zh, /重复测到的点太少.*再测一次/);
  assert.deepEqual([recoveryAction(timed).id, recoveryAction(timed).label.zh], ['coverage', '接着测']);
  assert.equal(recoveryAction(few).id, 'measure');
  assert.equal(recoveryAction(timed, {skipSupported: true}).id, 'coverage');
});
test('an older measurement in use is named beside the newer one that failed', () => {
  const entry = (old, newer, status = 'correction_unvalidated') => ({geo: old,
    calibration_issue: {geo: newer, previous_usable: true, completion_status: status, can_resume: true}});
  const [a, b] = ['results/geo-E-20261214-093000', 'results/geo-E-20261215-100000'];
  const found = passedOver({path: a, source: 'batch'}, [entry(a, b)]);
  assert.deepEqual(found, {geo: a, newer: b, can_resume: true});
  assert.match(olderInUse(found).zh, /12-15 10:00.*12-14 09:30.*接着测/);
  assert.equal(passedOver({path: 'D:\\w\\results\\geo-E-20261214-093000\\summary.json', source: 'latest'}, [entry(a, b)])?.newer, b);
  assert.equal(passedOver({path: a, source: 'batch'}, [entry(a, b, 'coverage_incomplete')]), null, 'another reason is not this one');
  assert.equal(passedOver({path: a, source: 'batch'}, [entry('results/geo-F-20261101-000000', b)]), null, 'another batch');
  assert.equal(passedOver({path: b, source: 'latest'}, [entry(b, a)]), null, 'an older failure is past');
  assert.equal(passedOver({path: null, source: 'none'}, [entry(a, b)]), null);
  assert.equal(measuredAt('results/mine'), null);
});
