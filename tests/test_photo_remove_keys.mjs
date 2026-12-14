import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

// The page's photo removal, run as is: which ids and upload keys it sends, and what it forgets afterwards.
const source = await readFile(new URL('../discprobe/web/home/calibrate.js', import.meta.url), 'utf8');
const body = source.slice(source.indexOf('function photoUploadKey('), source.indexOf('\nfunction photoBurnArgs('));
assert.ok(body.includes('async function removePhotos('));
const load = (capable, request) => new Function('hasCapability', 'api', `${body}\nreturn {photoUploadKey, removePhotos};`)(
  name => capable && name === 'photo-upload-cancel', {backend:{request}});

const uploaded = {file:{name:'a.jpg'}}, arrived = {file:{name:'b.jpg'}, id:'b'.repeat(32)}, phone = {id:'c'.repeat(32)};
{ // with the capability: a computer photo not on the computer yet is named by a key now, the one its upload will use
  const calls = [];
  const {photoUploadKey, removePhotos} = load(true, async (...args) => { calls.push(args); return {}; });
  const u = {run:'r1', flow:{photoUploads:new Map([[arrived.file, arrived.id], [uploaded.file, 'stale']])}};
  await removePhotos(u, [uploaded, arrived, phone]);
  const [[path, payload]] = calls;
  assert.equal(path, '/api/photo-delete');
  assert.deepEqual(payload.photos, [arrived.id, phone.id]);
  assert.equal(payload.uploads.length, 1);
  assert.match(payload.uploads[0], /^[0-9a-f]{32}$/);
  assert.equal(photoUploadKey(u.flow, uploaded.file), payload.uploads[0], 'an upload started after the removal is refused by this key');
  assert.equal(u.flow.photoUploads.size, 0, 'removed photos are forgotten');
}
{ // a refused removal forgets nothing
  const {removePhotos} = load(true, async () => { throw Object.assign(new Error('busy'), {status:409, code:'photo_read_running'}); });
  const u = {run:'r1', flow:{photoUploads:new Map([[arrived.file, arrived.id]])}};
  await assert.rejects(removePhotos(u, [arrived]), e => e.code === 'photo_read_running');
  assert.equal(u.flow.photoUploads.size, 1);
}
{ // without the capability (an older core): no upload keys, and nothing is sent for a photo without an id
  const calls = [];
  const {removePhotos} = load(false, async (...args) => { calls.push(args); return {}; });
  const u = {run:'r1', flow:{}};
  await removePhotos(u, [uploaded]);
  assert.equal(calls.length, 0);
  await removePhotos(u, [uploaded, arrived]);
  assert.deepEqual(calls[0][1], {run:'r1', photos:[arrived.id]});
  assert.equal(u.flow.uploadKeys, undefined);
}
console.log('PASS photo remove keys: upload keys made at removal, kept for the later upload, none without the capability');
