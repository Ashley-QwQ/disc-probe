// Window projection with a laterally translated camera and a fixed front plane.
export const HOLO_DEFAULT = Object.freeze({text: '', font: 'Archivo', depth: 6, parallax: 1, mode: 'white'});
export const HOLO_FONTS = ['Archivo', 'Mona Sans'];

export function projectionSlice(depth, angle, distance) {
  const scale = distance / (distance + depth);
  return {scale, shift: depth * Math.tan(angle * Math.PI / 180) * scale};
}

export function textSettings(value) {
  const clamp = (x, fallback, low, high) => Number.isFinite(x) ? Math.min(high, Math.max(low, x)) : fallback;
  return {
    text: String(value?.text ?? '').slice(0, 120).split('\n').slice(0, 6).join('\n'),
    font: HOLO_FONTS.includes(value?.font) ? value.font : HOLO_DEFAULT.font,
    depth: clamp(value?.depth, HOLO_DEFAULT.depth, 0, 16),
    parallax: clamp(value?.parallax, HOLO_DEFAULT.parallax, 0, 1.5),
    mode: value?.mode === 'free' ? 'free' : 'white',
    ...(Array.isArray(value?.fade) && value.fade.length === 16 ?
      {fade: value.fade.map(x => clamp(x, 1, 0, 1))} : {}),
  };
}

export function frame(layer, model) {
  const a = layer.rot * Math.PI / 180;
  const shift = Math.max(...model.angles.map(angle => Math.abs(
    projectionSlice(layer.holo.depth, angle * layer.holo.parallax, model.distance_mm).shift)));
  return [layer.width + 2 * shift * Math.abs(Math.cos(a)),
    layer.width * layer.h / layer.w + 2 * shift * Math.abs(Math.sin(a))];
}

export function drawView(g, face, layer, angle, distance, size) {
  const depth = layer.holo.depth;
  const a = layer.rot * Math.PI / 180;
  const viewAngle = angle * layer.holo.parallax;
  const sx = g.canvas.width / size[0], sy = g.canvas.height / size[1];
  const w = layer.width * sx, h = layer.width * layer.h / layer.w * sy;
  const spread = Math.abs(projectionSlice(depth, viewAngle, distance).shift) * Math.max(sx, sy);
  const steps = depth > 0 ? Math.min(256, Math.ceil(spread * 2 + Math.max(w, h) * depth / distance)) : 0;
  g.clearRect(0, 0, g.canvas.width, g.canvas.height);
  for (let i = steps; i >= 0; --i) {
    const z = i ? depth * i / steps : 0;
    const {scale, shift} = projectionSlice(z, viewAngle, distance);
    const side = viewAngle >= 0 ? .59 : .46;
    g.filter = i ? `brightness(${side - .12 * i / steps})` : 'none';
    g.drawImage(face, (g.canvas.width - w * scale) / 2 + shift * Math.cos(a) * sx,
      (g.canvas.height - h * scale) / 2 - shift * Math.sin(a) * sy, w * scale, h * scale);
  }
  g.filter = 'none';
}

export async function textFace(settings, width = 500, height = 300) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const g = canvas.getContext('2d');
  const lines = settings.text.split('\n');
  const family = settings.font === 'Mona Sans' ? 'Holo Mona Sans' : 'Archivo';
  await document.fonts.load(`800 80px "${family}"`, settings.text);
  const font = size => `800 ${size}px "${family}", "Microsoft YaHei UI", sans-serif`;
  g.font = font(100);
  const longest = Math.max(1, ...lines.map(line => g.measureText(line).width));
  const size = Math.min(100 * width * .90625 / longest, height * .84375 / (1.18 * lines.length));
  g.font = font(size);
  g.fillStyle = '#f5f5f5';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  lines.forEach((line, i) => g.fillText(line, width / 2, height / 2 + (i - (lines.length - 1) / 2) * size * 1.18));
  return canvas;
}

export function targetView(layer, model, index, canvas = document.createElement('canvas')) {
  const size = frame(layer, model);
  canvas.width = Math.max(1, Math.round(size[0] / model.pixel_mm));
  canvas.height = Math.max(1, Math.round(size[1] / model.pixel_mm));
  drawView(canvas.getContext('2d'), layer.src, layer, model.angles[index], model.distance_mm, size);
  return canvas;
}

export function usable(layer, model, rings, minimum = 1) {
  const size = frame(layer, model);
  if (Math.max(...size) > 40 || size.reduce((w, h) => w * h) / model.pixel_mm ** 2 > model.max_pixels) return false;
  const a = layer.rot * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
  const nx = Math.ceil(size[0] * 2), ny = Math.ceil(size[1] * 2);
  for (let j = 0; j <= ny; ++j) {
    const v = (j / ny - .5) * size[1];
    for (let i = 0; i <= nx; ++i) {
      const u = (i / nx - .5) * size[0], x = layer.x + c * u - s * v, y = layer.y + s * u + c * v;
      const col = Math.round((x - model.origin_mm[0]) / model.step_mm);
      const row = Math.round((model.origin_mm[1] + y) / model.step_mm);
      const radius = Math.hypot(x, y);
      if (col < 0 || row < 0 || col >= model.side || row >= model.side || model.counts[row * model.side + col] < minimum
          || radius < model.min_radius_mm || radius >= model.max_radius_mm
          || !rings.some(([inner, outer]) => radius >= inner && radius <= outer)) return false;
    }
  }
  return true;
}
