// Reading photos stops when the first ones all fail (run photo, stop_after): what the result means. No browser, no core.
import assert from 'node:assert/strict';
import test from 'node:test';
import {bentRetake, isUnread, photoReasons, photoReasonWords, photoStage, stoppedEarly, stopWords} from '../discprobe/web/home/photowords.mjs';

const bad = (id, status, more = {}) => ({id, verdict: 'unsure', status, ...more}), skipped = id => bad(id, 'not_read', {reason: 'Reading stopped'});

test('a stopped read counts what failed and what is left, with the commonest reason first', () => {
  const stop = stoppedEarly({stopped_early: {read: 3, left: 2, statuses: {no_rim: 1, weak_peak: 2}},
    per_photo: [bad('a', 'no_rim'), bad('b', 'weak_peak'), bad('c', 'weak_peak'), skipped('d'), skipped('e')]});
  assert.deepEqual([stop.failed, stop.left, stop.retake], [3, 2, true]);
  assert.equal(stop.reason, photoReasons.weak_peak);
  assert.equal(stopWords.head(stop.failed).zh, '3 张都没读出来，先停下了');
  assert.equal(stopWords.rest(stop.left).zh, '继续读剩下的 2 张');
});
test('the listing alone, without stopped_early, gives the same state after a reload', () => {
  const stop = stoppedEarly({per_photo: [bad('a', 'no_rim'), bad('b', 'duplicate_photo'), bad('c', 'no_rim'), skipped('d')]});
  assert.deepEqual([stop.failed, stop.left, stop.reason], [2, 1, photoReasons.no_rim]);
});
test('nothing stopped when every photo was read, or when one passed', () => {
  assert.equal(stoppedEarly(null), null);
  assert.equal(stoppedEarly({per_photo: [bad('a', 'no_rim')]}), null);
  assert.equal(stoppedEarly({per_photo: [{id: 'a', verdict: 'ok', status: 'ok'}, skipped('b')]}), null);
});
test('a picture that is itself bent is not sent back for another photo', () => {
  const bent = bad('a', 'shape_not_1_over_r', {reject_stage: 'consistency', phi: {status: 'bent'}});
  const stop = stoppedEarly({per_photo: [bent, {...bent, id: 'b'}, skipped('c')]});
  assert.equal(stop.reason, bentRetake); assert.equal(stop.retake, false);
});
test('an unread photo is not a failed one', () => {
  const photo = skipped('a'), stage = photoStage(photo, {photos: [photo], read_photos: []});
  assert.ok(isUnread(photo));
  assert.deepEqual([stage.stage, stage.act.zh, stage.act.en], ['unread', '还没读', 'Not read yet']);
  assert.match(photoReasonWords(photo).zh, /^还没读：/);
  assert.equal(photoStage(photo, {analysis: {state: 'reading', photos: ['a'], seconds: 3}}).stage, 'reading');
  assert.equal(photoStage(bad('b', 'no_rim'), {}).stage, 'retake');
});
