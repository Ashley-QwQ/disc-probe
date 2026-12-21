import assert from 'node:assert/strict';
import {test} from 'node:test';
import {drawFileGuides,fileArguments,filePictureRange,occupiedRings,localFilesAvailable} from '../discprobe/web/home/design/disc-files.mjs';
const files={folder:'D:/data',where:'outer',layout:{files_margin:.05,writable_sectors:2000,
  occupied_radius_mm:[[24,25],[50,55]],margin_radius_mm:[55,56],picture_radius_mm:[[25,50]]}};
assert.deepEqual(fileArguments(files),{files:'D:/data',files_at:'outer',files_margin:.05,writable_sectors:2000});
assert.deepEqual(filePictureRange(files,[24.5,56]),[25,50]);
assert.deepEqual(filePictureRange(null,[24.5,56]),[24.5,56]);
assert.equal(occupiedRings(files).length,3);
assert(localFilesAvailable('localhost'));
assert(!localFilesAvailable('192.168.1.2'));
assert.throws(()=>fileArguments({folder:'D:/data'}));
console.log('disc-files: 7 assertions passed');

function guideRadii(rings, picture, view = {cx: 10, cy: 20, s: 4}) {
  const radii = [];
  const g = {
    save() {}, restore() {}, beginPath() {}, clip() {}, fillRect() {},
    moveTo() {}, lineTo() {}, stroke() {},
    arc(_x, _y, radius) { radii.push(radius); },
  };
  drawFileGuides(g, view, rings, name => name, picture);
  return radii;
}

test('a narrow inner ring widens toward the hub', () => {
  assert.deepEqual(guideRadii([[24.25, 24.3125]], [24.3125, 57]), [97.25, 95.25]);
});

test('a narrow outer ring widens toward the rim', () => {
  assert.deepEqual(guideRadii([[57, 57.0625]], [25, 57]), [230, 228]);
});

test('rings at or above two pixels keep both radii', () => {
  assert.deepEqual(guideRadii([[24, 24.5], [55, 56.25]], [25, 55]), [98, 96, 225, 220]);
});

test('empty rings are skipped', () => {
  assert.deepEqual(guideRadii([[24, 24], [25, 24]], [25, 57]), []);
});

test('each occupied segment is drawn, with inward widening between picture regions', () => {
  const rings = [[24, 24.0625], [40, 40.0625], [55, 55.125], [56, 58]];
  assert.deepEqual(guideRadii(rings, [24.0625, 55]), [96.25, 94.25, 160.25, 158.25, 222, 220, 232, 224]);
  assert.deepEqual(rings, [[24, 24.0625], [40, 40.0625], [55, 55.125], [56, 58]]);
});

test('a tilted guide keeps two pixels on the compressed axis', () => {
  const squash = Math.cos(Math.PI / 6);
  const [outer, inner] = guideRadii([[57, 57.0625]], [25, 57], {cx: 0, cy: 0, s: 4, squash});
  assert.equal(inner, 228);
  assert(Math.abs((outer - inner) * squash - 2) < 1e-9);
});
