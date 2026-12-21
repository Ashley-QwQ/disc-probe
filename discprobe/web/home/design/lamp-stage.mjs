// Portions adapted from Discratcher, Copyright (C) 2026 Yigu Wang, GPL-3.0-or-later
// discRenderer.ts: adapt the moulded rings, reflected room and radial diffraction to a
// Canvas 2D stage in disc millimetres. The protected annulus belongs to DP's renderer.
// Default: the reflective studio. ?lampStage=bench is the darker table; ?lampStage=none, no stage.
const requested = new URLSearchParams(globalThis.location?.search).get("lampStage");
export const lampStage = requested === "none" ? null : requested === "bench" ? "bench" : "studio";

const turn = 2 * Math.PI;

function gradient(g, stops) {
  for (const [offset, colour] of stops) g.addColorStop(offset, colour);
  return g;
}

// Wyman et al.'s CIE 1931 fit, as used by Discratcher. Only the relative colour of
// the exposed grooves is needed; the material and exposure of the work remain DP's.
function spectrum(nm) {
  const lobe = (peak, lo, hi) => Math.exp(-.5 * ((nm - peak) / (nm < peak ? lo : hi)) ** 2);
  const x = 1.056*lobe(599.8,37.9,31) + .362*lobe(442,16,26.7) - .065*lobe(501.1,20.4,26.2);
  const y = .821*lobe(568.8,46.9,40.5) + .286*lobe(530.9,16.3,31.1);
  const z = 1.217*lobe(437,11.8,36) + .681*lobe(459,26,13.8);
  return [3.2406*x-1.5372*y-.4986*z, -.9689*x+1.8758*y+.0415*z, .0557*x-.204*y+1.057*z]
    .map(c => 255 * Math.min(1, Math.max(0, c)) ** (1/2.4));
}

const colours = Array.from({length: 301}, (_, i) => spectrum(400 + i));
let lastGrooves;
function grooves({flash, camera}, [inner, outer], dataRings) {
  const key = JSON.stringify([flash, camera, inner, outer, dataRings]);
  if (lastGrooves?.key === key) return lastGrooves.canvas;
  // A small, bounded scenery texture. Its direction samples are independent of zoom,
  // theme and rotation about the disc normal. Only unprotected lead/data bands emit.
  const side = 256, canvas = lastGrooves?.canvas ?? document.createElement("canvas");
  if (canvas.width !== side) canvas.width = canvas.height = side;
  const ctx = canvas.getContext("2d"), image = ctx.createImageData(side, side);
  for (let row = 0; row < side; row++) {
    const y = 60 - (row + .5) * 120 / side;
    for (let col = 0; col < side; col++) {
      const x = (col + .5) * 120 / side - 60, r2 = x*x + y*y;
      if (r2 < 22.6**2 || r2 > 58.7**2 || (r2 >= inner**2 && r2 <= outer**2)) continue;
      const r = Math.sqrt(r2), lx = flash[0]-x, ly = flash[1]-y, vx = camera[0]-x, vy = camera[1]-y;
      const il = 1/Math.sqrt(lx*lx + ly*ly + flash[2]**2), iv = 1/Math.sqrt(vx*vx + vy*vy + camera[2]**2);
      const hx = lx*il + vx*iv, hy = ly*il + vy*iv;
      const across = Math.abs(hx*x + hy*y)/r, along = (hy*x - hx*y)/r;
      const nm = Math.round(740 * across); // DVD pitch in nm, first diffraction order
      const rgb = colours[nm - 400];
      if (!rgb) continue;
      const plain = dataRings.some(([a,b]) => r >= a && r <= b);
      const weight = Math.exp(-((along/.045)**2)) * (plain ? .15 : .72);
      const i = 4*(row*side + col);
      image.data[i] = rgb[0]; image.data[i+1] = rgb[1]; image.data[i+2] = rgb[2];
      image.data[i+3] = 255*weight;
    }
  }
  ctx.putImageData(image, 0, 0);
  lastGrooves = {key, canvas};
  return canvas;
}

// Call after the normal lamp frame. Mask the entire artwork, including a device-pixel
// guard for antialiasing at each elliptical boundary. Units inside the clip are mm.
// onDesk: the page has its own desk under the canvas, so the stage lays only the disc's shadow on it.
export function drawLampStage(g, {w, h, cx, cy, s, dpr, squash = 1}, pose, artwork, dataRings, dark, onDesk = false) {
  if (!lampStage || !artwork || !(s > 0 && squash > 0)) return;
  const studio = lampStage === "studio";
  const [a,b] = artwork, guard = 1.5/(s*dpr*squash);
  const left = -cx/s, top = -cy/(s*squash), width = w/s, height = h/(s*squash);
  g.save();
  g.translate(cx, cy); g.scale(s, s*squash);
  g.beginPath();
  g.rect(left, top, width, height);
  for (const r of [b+guard, Math.max(0, a-guard)]) {
    g.moveTo(r, 0); g.arc(0, 0, r, 0, turn);
  }
  g.clip("evenodd");

  const ground = dark ? "#121a1e" : "#e4dfd7";
  const shade = dark ? "#090f12" : "#aba69f";
  const {flash, camera} = pose;
  const angle = Math.atan2(-flash[1], flash[0]);
  const dx = Math.cos(angle), dy = Math.sin(angle);
  const pool = gradient(g.createRadialGradient(16*dx,16*dy,0,16*dx,16*dy,118),
    [[0, dark ? "#354044" : "#f4f1eb"], [1,ground]]);
  if (onDesk) {
    g.clearRect(left, top, width, height);
    // Same upper-right lamp and 3 mm of height as the design page's disc.
    const cast = gradient(g.createRadialGradient(-1.7,.9,56,-1.7,.9,66),
      [[0,`rgba(0,0,0,${dark ? .7 : .34})`], [.5,`rgba(0,0,0,${dark ? .4 : .15})`], [1,"rgba(0,0,0,0)"]]);
    g.fillStyle = cast; g.fillRect(-70,-70,140,140);
  } else {
    g.fillStyle = studio ? pool : (dark ? "#101619" : "#302f2d");
    g.fillRect(left, top, width, height);
  }
  if (studio && !onDesk) {
    const shadow = gradient(g.createRadialGradient(-3*dx,-3*dy,51,-3*dx,-3*dy,64),
      [[0,"rgba(0,0,0,.34)"], [.8,"rgba(0,0,0,.16)"], [1,"rgba(0,0,0,0)"]]);
    g.fillStyle = shadow; g.fillRect(-68,-68,136,136);
  }
  const metal = gradient(g.createConicGradient(angle,0,0), studio
    ? [[0,"#e8e6df"], [.045,"#fafaf6"], [.11,"#999c9c"], [.24,"#464a4c"], [.46,"#9fa5a6"],
       [.50,"#e2e0db"], [.54,"#787d81"], [.72,"#3a4043"], [.9,"#858c8c"], [1,"#e8e6df"]]
    : [[0,"#acaca6"], [.23,"#626463"], [.54,"#878985"], [.78,"#575a59"], [1,"#acaca6"]]);
  // Leave the hole open to its backing. Layer the clear rim, mirror band and clamp
  // shoulder as annuli, so a transparent substrate can pick up the stage below it.
  function ring(inner, outer, fill) {
    g.fillStyle = fill; g.beginPath();
    g.arc(0,0,outer,0,turn); g.moveTo(inner,0); g.arc(0,0,inner,0,turn,true); g.fill("evenodd");
  }
  ring(7.5,60,studio ? "rgba(163,175,179,.33)" : "rgba(158,166,166,.22)");
  ring(18,59.3,metal);
  ring(22.6,58.7,studio ? "rgba(49,45,57,.57)" : "rgba(37,38,38,.65)");
  if (studio) {
    g.drawImage(grooves(pose, artwork, dataRings), -60,-60,120,120);
    // Intersection with z=0 of the eye-to-virtual-flash line (planar mirror).
    const t = camera[2]/(camera[2]+flash[2]);
    if (Number.isFinite(t)) {
      const x = camera[0]+t*(flash[0]-camera[0]), y = -(camera[1]+t*(flash[1]-camera[1]));
      const glint = gradient(g.createRadialGradient(x,y,0,x,y,3.4),
        [[0,"rgba(255,255,249,.88)"], [.32,"rgba(255,255,249,.47)"], [1,"rgba(255,255,249,0)"]]);
      ring(7.5,60,glint);
    }
  }
  ring(7.5,7.85,metal);
  ring(16.6,17.15,metal);
  ring(17.15,17.45,shade);
  ring(59.65,60,metal);
  g.restore();
}
