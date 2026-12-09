// LampFrame.rows in lamp-optics.mjs. Positions are in mm and the accumulation is in linear light.
struct Optics {
  counts: vec4<u32>,       // image side, samples per side of pixel, coverage side, materials
  camera: vec4<f32>,       // xyz, lamp angular size
  flash: vec4<f32>,        // xyz, squared distance from disc centre
  pose: vec4<f32>,         // cos, sin, texture delta scale, sample spacing
  disc: vec4<f32>,         // inner/outer writable radii, texture gain, desaturation factor
  delta: vec4<f32>,        // start, inverse step, last index, CMF offset (in floats)
  wavelength: vec4<f32>,   // start, inverse step, last index, pitch in nm
  gains: vec4<f32>,        // rainbow, glare, zero-order darkening
  veil: vec4<f32>,
  red: vec4<f32>,          // each row of the XYZ to linear sRGB matrix
  green: vec4<f32>,
  blue: vec4<f32>,
  mask: vec4<f32>,         // hub and edge radii
}

struct Tone {
  side: u32,
  gain: f32,
  hub: f32,
  edge: f32,
  fill: u32,
  power: f32,
}

struct Light {
  rgb: vec3<f32>,
  glare: f32,
  boundary: bool,
}

@group(0) @binding(0) var<uniform> optics: Optics;
@group(0) @binding(1) var<storage, read> coverage: array<u32>;
@group(0) @binding(2) var<storage, read> materials: array<vec4<f32>>;
@group(0) @binding(3) var<storage, read> curves: array<f32>;
@group(0) @binding(4) var<storage, read_write> pixels: array<vec4<f32>>;
@group(0) @binding(5) var<storage, read_write> brightness: array<f32>;
@group(0) @binding(6) var<uniform> tone: Tone;
@group(0) @binding(7) var<storage, read_write> rgba: array<u32>;
@group(0) @binding(8) var<storage, read> axes: array<vec2<u32>>;

fn triple(i: u32) -> vec3<f32> {
  return vec3<f32>(curves[i], curves[i + 1u], curves[i + 2u]);
}

fn interpolate(offset: u32, f: f32, last: f32) -> vec3<f32> {
  let i = u32(f);
  let a = triple(offset + 3u * i);
  let b = triple(offset + 3u * min(i + 1u, u32(last)));
  return a + (b - a) * fract(f);
}

fn linear_rgb(xyz: vec3<f32>) -> vec3<f32> {
  return max(vec3<f32>(dot(optics.red.xyz, xyz), dot(optics.green.xyz, xyz),
    dot(optics.blue.xyz, xyz)), vec3<f32>(0));
}

fn covered(index: vec2<i32>, n: u32) -> u32 {
  let cell = vec2<u32>(clamp(index, vec2<i32>(0), vec2<i32>(i32(n - 1u))));
  return coverage[cell.y * n + cell.x];
}

fn shade(point: vec2<f32>, sample: vec2<u32>, r: f32) -> Light {
  let axis = point * select(0.0, 1.0 / r, r > 0.0);
  let view = optics.camera.xyz - vec3<f32>(point, 0);
  let lamp = optics.flash.xyz - vec3<f32>(point, 0);
  let ld2 = dot(lamp, lamp);
  let sum = view.xy * inverseSqrt(dot(view, view)) + lamp.xy * inverseSqrt(ld2);
  let dt = abs(dot(sum, vec2<f32>(-axis.y, axis.x)));
  let dr = dot(sum, axis);
  let irr = optics.flash.w / ld2;
  let lamp_ang = optics.camera.w;

  var xyz = vec3<f32>(0);
  var attenuation = 0.0;
  // A float32 roundoff at a hard boundary can select a different material or
  // enter/leave a spectral table. Mark such pixels for a float64 replay.
  var boundary = abs(r - optics.disc.x) < 0.00003 || abs(r - optics.disc.y) < 0.00003
    || abs(r - 22.6) < 0.00003 || abs(r - 58.7) < 0.00003;
  if (r >= optics.disc.x && r < optics.disc.y) {
    let n = optics.counts.z;
    var cover: u32;
    if (optics.gains.w != 0) {
      cover = coverage[axes[sample.y].y * n + axes[sample.x].x];
    } else {
      let side = optics.counts.x * optics.counts.y;
      let relative = vec2<f32>(vec2<i32>(2u * sample + 1u) - i32(side)) * (f32(n) / f32(2u * side));
      let rotated = vec2<f32>(dot(relative, vec2<f32>(optics.pose.x, -optics.pose.y)),
        dot(relative, vec2<f32>(optics.pose.y, optics.pose.x))) + f32(n % 2u) * 0.5;
      let centre = i32(n / 2u);
      let index = vec2<i32>(floor(rotated)) + centre;
      cover = covered(index, n);
      let rounded = round(rotated);
      let near = abs(rotated - rounded) <= vec2<f32>(f32(n) * 0.0000003);
      let other = vec2<i32>(rounded) + centre - vec2<i32>(select(vec2<i32>(0), vec2<i32>(1), rotated >= rounded));
      boundary = boundary || (near.x && covered(vec2<i32>(other.x, index.y), n) != cover)
        || (near.y && covered(vec2<i32>(index.x, other.y), n) != cover)
        || (near.x && near.y && covered(other, n) != cover);
    }
    let b = f32((cover >> 16u) & 255u) / 255.0;
    for (var q = 0u; q < 2u; q++) {
      let slot = (cover >> (q * 8u)) & 255u;
      let share = select(1.0 - b, b, q == 1u);
      if (share <= 0 || slot >= optics.counts.w) { continue; }
      let mat = materials[slot];  // curve offset (-1 for none), scale, darkening
      attenuation += share * mat.z;
      let f = (dt * optics.pose.z * mat.y - optics.delta.x) * optics.delta.y;
      if (mat.x >= 0) {
        boundary = boundary || abs(f) < 0.001 || abs(f - optics.delta.z) < 0.001;
        if (f >= 0 && f <= optics.delta.z) {
          xyz += share * interpolate(u32(mat.x), f, optics.delta.z);
        }
      }
    }
    xyz *= irr * optics.disc.z;
  }

  var rgb = linear_rgb(xyz);
  let grey = (rgb.r + rgb.g + rgb.b) / 3;
  rgb = vec3<f32>(grey) + optics.disc.w * (rgb - grey);
  if (r > 22.6 && r < 58.7 && dt < 9 * lamp_ang) {
    let spread = dt / lamp_ang;
    let weight = exp(-0.5 * spread * spread) * irr * optics.gains.x;
    let f = (optics.wavelength.w * abs(dr) - optics.wavelength.x) * optics.wavelength.y;
    boundary = boundary || (weight > 1e-12 && (abs(f) < 0.001 || abs(f - optics.wavelength.z) < 0.001));
    if (weight > 1e-12 && f >= 0 && f <= optics.wavelength.z) {
      rgb += linear_rgb(weight * interpolate(u32(optics.delta.w), f, optics.wavelength.z));
    }
  }

  let e = clamp((length(vec2<f32>(dt, dr)) / 2 - lamp_ang) / (0.12 * lamp_ang), -60.0, 60.0);
  let wg = select(1.0 / (1.0 + exp(e)), 0.0, e > 40);
  let glare = optics.gains.y * wg * irr;
  let mirror = clamp(1 - optics.gains.z * attenuation, 0.0, 1.0);
  return Light(rgb + (glare * vec3<f32>(0.95, 1, 1.05) + optics.veil.xyz) * mirror, wg, boundary);
}

@compute @workgroup_size(8, 8)
fn sample_optics(@builtin(global_invocation_id) xy: vec3<u32>) {
  let side = optics.counts.x;
  if (xy.x >= side || xy.y >= side) { return; }
  let k = optics.counts.y;
  // A pixel wholly outside both the exposure ring and the visible surface
  // only needs the mean radius for the transparent/filled mask.
  let centre = (vec2<f32>(xy.xy) + 0.5) * (120.0 / f32(side)) - 60;
  let reach = 0.707107 * f32(k - 1u) * optics.pose.w + 0.00003;
  let centre_r = length(centre);
  let lit_pixel = centre_r + reach >= min(24, optics.mask.x)
    && centre_r - reach < max(58, optics.mask.y);
  var total = vec3<f32>(0);
  var radius = 0.0;
  var glare = 0.0;
  var boundary = false;
  for (var y = 0u; y < k; y++) {
    for (var x = 0u; x < k; x++) {
      let sample = xy.xy * k + vec2<u32>(x, y);
      let offset = (vec2<f32>(sample) + 0.5) * optics.pose.w;
      let point = vec2<f32>(offset.x - 60, 60 - offset.y);
      let r = length(point);
      radius += r;
      if (lit_pixel) {
        let lit = shade(point, sample, r);
        total += lit.rgb;
        glare = max(glare, lit.glare);
        boundary = boundary || lit.boundary;
      }
    }
  }
  let mean = vec4<f32>(total, radius) / f32(k * k);
  let i = xy.y * side + xy.x;
  pixels[i] = mean;
  let radius_edge = abs(mean.a - 60) < 0.00003 || abs(mean.a - 7.5) < 0.00003
    || abs(mean.a - 24) < 0.00003 || abs(mean.a - 58) < 0.00003
    || abs(mean.a - optics.mask.x) < 0.00003 || abs(mean.a - optics.mask.y) < 0.00003;
  let candidate = mean.a > 24 && mean.a < 58 && glare < 0.01;
  boundary = radius_edge || (boundary && mean.a >= 24 && mean.a < 58) || abs(glare - 0.01) < 0.000001;
  brightness[i] = select(select(-1.0, (mean.r + mean.g + mean.b) / 3, candidate), -2.0, boundary);
}

fn srgb(value: vec3<f32>) -> vec3<u32> {
  // Quantize linear light to the CPU renderer's 65,537-entry sRGB lookup grid.
  var v = floor(clamp(value, vec3<f32>(0), vec3<f32>(1)) * 65536 + 0.5) / 65536;
  if (tone.power != 1.0) { v = pow(v, vec3<f32>(tone.power)); }
  let encoded = select(1.055 * pow(v, vec3<f32>(1.0 / 2.4)) - 0.055, 12.92 * v, v <= vec3<f32>(0.0031308));
  return vec3<u32>(floor(encoded * 255 + 0.5));
}

@compute @workgroup_size(8, 8)
fn encode(@builtin(global_invocation_id) xy: vec3<u32>) {
  if (xy.x >= tone.side || xy.y >= tone.side) { return; }
  let i = xy.y * tone.side + xy.x;
  let pixel = pixels[i];
  if (pixel.a >= 60 || pixel.a < 7.5) {
    rgba[i] = 0u;
  } else if (pixel.a < tone.hub || pixel.a >= tone.edge) {
    rgba[i] = tone.fill;
  } else {
    let rgb = srgb(pixel.rgb * tone.gain);
    rgba[i] = rgb.r | (rgb.g << 8u) | (rgb.b << 16u) | 0xff000000u;
  }
}
