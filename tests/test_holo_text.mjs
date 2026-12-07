import assert from 'node:assert/strict';
import {drawView, frame, projectionSlice, textSettings} from '../discprobe/web/home/design/holo-text.mjs';

const layer = {width:12, w:200, h:100, rot:0, holo:textSettings({text:'ONE\nTWO'})};
const model = {angles:[-9, 0, 9], distance_mm:249};

function outline(depth, angle) {
  const l = {...layer, holo:{...layer.holo, depth}};
  const draws = [];
  const face = {};
  const g = {canvas:{width:600, height:240}, clearRect(){}, drawImage(source, x, y, w, h) {
    assert.equal(source, face);
    draws.push({x, y, w, h, filter:this.filter});
  }};
  drawView(g, face, l, angle, model.distance_mm, [16, 8]);
  const front = draws.at(-1);
  return {front, left:front.x - Math.min(...draws.map(d => d.x)),
    right:Math.max(...draws.map(d => d.x + d.w)) - front.x - front.w,
    dark:draws[0].filter};
}

const left = outline(6, -9), right = outline(6, 9), twice = outline(12, 9);
assert.deepEqual(left.front, right.front);
assert.deepEqual(right.front, twice.front);
assert.equal(right.left, 0);
assert.equal(left.right, 0);
assert(right.right > 0 && Math.abs(left.left - right.right) < .001);
assert(Math.abs(twice.right / right.right - 2) < .06);
assert.notEqual(left.dark, right.dark);
assert.deepEqual(projectionSlice(0, 9, model.distance_mm), {scale:1, shift:0});
assert(frame(layer, model)[0] > layer.width);
assert.equal(textSettings({depth:6, parallax:3}).parallax, 1.5);
console.log(`Front fixed; side width ${right.right.toFixed(2)} → ${twice.right.toFixed(2)} pixels at 6 → 12 mm.`);
