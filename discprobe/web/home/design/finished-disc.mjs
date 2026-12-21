// The disc on the desk after a burn: the design saved with that burn, on a mirror that catches the lamp.
// Scenery for the page only. The picture is the saved 512 px design, never a photograph or a prediction.
import {drawLampStage} from './lamp-stage.mjs';

const TAU = 2 * Math.PI, IN = 22.6, OUT = 58.7;               // mm: the mirror band's edges in lamp-stage.mjs
const BASE = {dvd: ['#c9c6d3', '#8d889c', '#f3f2f6'], cd: ['#c3cdcd', '#83908f', '#f1f6f5'], bd: ['#cfc6bb', '#968b7e', '#f7f3ee']};
// one fan of the first order, from the lamp's line outwards; as strong as its place on the disc
const FAN = [[0, '80,70,255'], [.22, '60,170,255'], [.42, '80,230,140'], [.6, '250,225,90'], [.8, '255,120,80'], [1, '220,60,130']];

function fan(g, at, spread, strength) {
  const c = g.createConicGradient(at, 0, 0), part = spread / TAU;
  c.addColorStop(0, `rgba(${FAN[0][1]},0)`);
  for (const [t, rgb] of FAN) c.addColorStop(part * (.08 + .84 * t), `rgba(${rgb},${strength * Math.sin(Math.PI * (.12 + .76 * t))})`);
  c.addColorStop(part, `rgba(${FAN.at(-1)[1]},0)`); c.addColorStop(1, `rgba(${FAN[0][1]},0)`);
  return c;
}

// turn: how far the light has moved round the disc, radians. 0 is where it comes to rest.
export function drawFinishedDisc(g, {w, h, cx, cy, s, dpr}, {image, media = 'dvd', turn = 0, dark = false} = {}) {
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  const lamp = -.95 + turn, [mid, low, high] = BASE[media] ?? BASE.dvd;
  drawLampStage(g, {w, h, cx, cy, s, dpr}, {flash: [150 * Math.cos(-lamp), 150 * Math.sin(-lamp), 330], camera: [0, 0, 330]},
    [IN, OUT], [], dark, true);
  g.save();
  g.translate(cx, cy); g.scale(s, s);
  g.beginPath(); g.arc(0, 0, OUT, 0, TAU); g.moveTo(IN, 0); g.arc(0, 0, IN, 0, TAU, true); g.clip('evenodd');
  const metal = g.createConicGradient(lamp, 0, 0);
  for (const [at, colour] of [[0, high], [.07, mid], [.2, low], [.36, mid], [.5, high], [.57, mid], [.72, low], [.9, mid], [1, high]]) metal.addColorStop(at, colour);
  g.fillStyle = metal; g.fillRect(-60, -60, 120, 120);
  for (const [at, spread, strength] of [[lamp + .16, .62, .62], [lamp - .16 - .5, .5, .34], [lamp + Math.PI + .14, .5, .5], [lamp + Math.PI - .14 - .4, .4, .28]]) {
    g.fillStyle = fan(g, at, spread, strength); g.fillRect(-60, -60, 120, 120);
  }
  if (image) {
    g.globalCompositeOperation = 'multiply'; g.globalAlpha = .88;      // a burned dark still catches a little light
    g.imageSmoothingQuality = 'high';
    g.drawImage(image, -60, -60, 120, 120);
  }
  g.restore();
}
