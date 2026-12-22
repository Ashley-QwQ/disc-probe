import assert from 'node:assert/strict';
import {photoSaveWords} from '../discprobe/web/home/guidance.mjs';

for (const frames of [-105, 206, 0]) {
  const words = photoSaveWords({written:true,frames});
  assert.match(words.zh, new RegExp(`${frames} frames`));
  assert.match(words.zh, /已保存照片偏移量.*与批次无关，换光驱要重拍/);
  assert.match(words.en, /Photo offset saved.*regardless of batch.*Retake photos if you change drives/);
  for (const lang of ['zh','en']) assert.doesNotMatch(words[lang], /guess|猜测/);
}
assert.equal(photoSaveWords({written:false,reason:'different_run'}).zh,
  '未保存照片偏移量：照片对应的是另一次测量。');
// A DVD photo result (not_cd) is not a refusal: the DIS preset just has no CD frames field (7e1fd20)
const dvd = photoSaveWords({written:false,reason:'not_cd',frames:0});
assert.match(dvd.zh, /预设里没有照片校正/);
assert.match(dvd.en, /leaves out the photo correction/);
// A DVD preset that has it says so, in millimetres.
assert.match(photoSaveWords({written: true, L_mm: 1.25}).en, /is in the preset \(1\.25 mm\)/);
for (const lang of ['zh','en']) assert.doesNotMatch(dvd[lang], /未保存|not saved|L = 0|0 frames/);
for (const reason of ['different_run','different_drive','unknown_drive','verdict_not_ok','missing_L','no_photo','invalid_photo',undefined]) {
  const words = photoSaveWords({written:false,reason,frames:0});
  assert.match(words.zh, /未保存照片偏移量：/);
  assert.match(words.en, /Photo offset not saved:/);
  for (const lang of ['zh','en']) assert.doesNotMatch(words[lang], /L = 0|0 frames|已保存|offset saved/);
}
assert.match(photoSaveWords({written:true,frames:NaN}).en, /not saved/);
console.log('Saved photo L and refusal stamps passed in zh and en');
