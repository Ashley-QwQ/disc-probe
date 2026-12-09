import { LampFrame, exposureLevel, materialCurve, toneEncoding, writeLampPixel } from "./lamp-optics.mjs";
import { lampTone } from "./lamp-tone.mjs";

export function packCoverage({ a, b, w }) {
  const packed = new Uint32Array(a.length);
  for (let i = 0; i < a.length; i++) packed[i] = a[i] | b[i] << 8 | w[i] << 16;
  return packed;
}

export function packMaterials(T, materials) {
  const packed = new Float32Array(materials.length * 4);
  const unknown = [];
  for (const [slot, material] of materials.entries()) {
    const { curve, scale, dark, known } = materialCurve(T, material);
    packed.set([curve ? (curve.byteOffset - T.xyz.byteOffset) / 4 : -1, scale, dark, 0], slot * 4);
    if (!known) unknown.push(material.id);
  }
  return { packed, unknown };
}

export function opticsUniform(T, n, slots, pose, { size, k, annulus, edge }) {
  const values = new Float32Array(52);
  new Uint32Array(values.buffer, 0, 4).set([size, k, n, slots]);
  const c = T.c, angle = ((pose.rotate ?? 0) % 360) * Math.PI / 180;
  let reference = T.meta.reference_y;
  if (reference == null) {
    reference = 0;
    for (const spec of ["A5", "B9"]) {
      const offset = T.index.get(spec) * T.dn * 3;
      for (let j = 0; j < T.dn; j++) reference = Math.max(reference, T.xyz[offset + 3 * j + 1]);
    }
  }
  values.set([
    ...pose.camera, Math.max(3 / Math.hypot(...pose.camera), .004),
    ...pose.flash, Math.hypot(...pose.flash) ** 2,
    Math.cos(angle), Math.sin(angle), pose.delta_scale ?? T.meta.delta_scale ?? 1, 120 / (size * k),
    annulus?.[0] ?? -1, annulus?.[1] ?? 1e9, c.TEX_GAIN / reference, 1 - c.DESATURATE,
    T.d0, 1 / T.dstep, T.dn - 1, T.xyz.length,
    T.c0, 1 / T.cstep, T.cn - 1, c.PITCH_UM * 1000,
    c.RAINBOW_GAIN, c.GLARE_GAIN, c.ZERO_ORDER_DARK, +(angle === 0),
    ...c.VEIL_RGB.map(v => v * c.VEIL), 0,
    ...T.m.subarray(0, 3), 0, ...T.m.subarray(3, 6), 0, ...T.m.subarray(6, 9), 0,
    c.HUB_MM, edge ?? c.EDGE_MM, 0, 0,
  ], 4);
  return values;
}

// Keep the float32 brightness distribution and the CPU's exact percentile rule.
export function readExposure(brightness) {
  let count = 0;
  for (let i = 0; i < brightness.length; i++) {
    const value = brightness[i];
    if (value >= 0) brightness[count++] = value;
  }
  return exposureLevel(brightness.subarray(0, count));
}

// Axis-aligned coverage is independent of pose. Use the original double-precision
// indexing order at zero rotation, where a rational grid can land exactly on many cell edges.
export function axisCells(n, side) {
  const cells = new Uint32Array(side * 2), step = 120 / side;
  const bound = value => Math.min(n - 1, Math.max(0, Math.floor(value * n / 120)));
  for (let i = 0; i < side; i++) {
    const distance = (i + .5) * step;
    cells[2 * i] = bound((distance - 60) + 60);
    cells[2 * i + 1] = bound(60 - (60 - distance));
  }
  return cells;
}

function replayBoundaries(T, cov, materials, pose, opts, brightness) {
  const pixels = [];
  let single;
  for (let i = 0; i < brightness.length; i++) {
    if (brightness[i] !== -2) continue;
    single ??= new LampFrame(T, cov, materials, pose, { ...opts, singlePixel: true });
    const x = i % opts.size, y = Math.floor(i / opts.size);
    single.rows(y, y + 1, x, x + 1, 0);
    const [R, G, B] = single.rgb, r = single.rs[0];
    brightness[i] = single.clear[0] && r > 24 && r < 58 ? (R + G + B) / 3 : -1;
    pixels.push({ i, r, R, G, B });
  }
  return pixels;
}

export class LampGpu {
  static async create(T, gpu = globalThis.navigator?.gpu) {
    const adapter = await gpu?.requestAdapter();
    if (!adapter) throw Error("WebGPU adapter unavailable");
    const device = await adapter.requestDevice();
    try {
      const response = await fetch(new URL("./lamp-gpu.wgsl", import.meta.url));
      if (!response.ok) throw Error(`lamp shader HTTP ${response.status}`);
      const module = device.createShaderModule({ code: await response.text() });
      const sample = await device.createComputePipelineAsync({ layout: "auto", compute: { module, entryPoint: "sample_optics" } });
      const encode = await device.createComputePipelineAsync({ layout: "auto", compute: { module, entryPoint: "encode" } });
      const renderer = new LampGpu(device, T, sample, encode);
      await renderer.checked(() => renderer.init());
      return renderer;
    } catch (error) {
      device.destroy();
      throw error;
    }
  }

  constructor(device, T, sample, encode) {
    Object.assign(this, { device, T, sample, encode });
    this.covers = new Map();
    device.lost.then(info => { this.loss = info.message || info.reason || "device lost"; });
  }

  async checked(task) {
    if (this.loss) throw Error(this.loss);
    this.device.pushErrorScope("internal");
    this.device.pushErrorScope("out-of-memory");
    this.device.pushErrorScope("validation");
    let result, errors;
    try {
      result = await task();
    } finally {
      errors = await Promise.all(Array.from({length: 3}, () => this.device.popErrorScope()));
    }
    const error = errors.find(Boolean);
    if (this.loss || error) throw Error(this.loss || error.message);
    return result;
  }

  init() {
    const { T } = this;
    if (T.xyz.length >= 2 ** 24) throw Error("lamp table exceeds float32 indexing range");
    const curves = new Float32Array(T.xyz.length + T.cmf.length);
    curves.set(T.xyz);
    curves.set(T.cmf, T.xyz.length);
    this.curves = this.upload(curves);
    this.opticsUniform = this.buffer(208, GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST);
    this.toneUniform = this.buffer(32, GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST);
  }

  buffer(size, usage) { return this.device.createBuffer({ size, usage }); }

  upload(values) {
    const buffer = this.buffer(values.byteLength, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST);
    this.device.queue.writeBuffer(buffer, 0, values);
    return buffer;
  }

  resetCoverage() {
    for (const item of this.covers.values()) {
      item.coverage.destroy();
      item.materials.destroy();
    }
    this.covers.clear();
    for (const entry of this.frame?.axes.values() ?? []) entry.input = entry.group = null;
  }

  prepare(cov, materials) {
    if (!this.covers.has(cov)) {
      const { packed, unknown } = packMaterials(this.T, materials);
      this.covers.set(cov, { coverage: this.upload(packCoverage(cov)), materials: this.upload(packed), unknown });
    }
    return this.covers.get(cov);
  }

  bind(pipeline, buffers) {
    return this.device.createBindGroup({ layout: pipeline.getBindGroupLayout(0),
      entries: buffers.map(([binding, buffer]) => ({ binding, resource: { buffer } })) });
  }

  resize(size) {
    if (this.frame?.size === size) return this.frame;
    for (const buffer of this.frame?.buffers ?? []) buffer.destroy();
    const bytes = size * size * 4;
    const storage = GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC;
    const pixels = this.buffer(bytes * 4, GPUBufferUsage.STORAGE);
    const brightness = this.buffer(bytes, storage);
    const rgba = this.buffer(bytes, storage);
    // The two passes read back in order, so the same mapped staging buffer serves both.
    const staging = this.buffer(bytes, GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST);
    const encodeGroup = this.bind(this.encode, [[4, pixels], [6, this.toneUniform], [7, rgba]]);
    this.frame = { size, bytes, pixels, brightness, rgba, staging, encodeGroup, axes: new Map(), buffers: [pixels, brightness, rgba, staging] };
    return this.frame;
  }

  sampleGroup(frame, input, n, k) {
    const key = `${n}:${k}`;
    if (!frame.axes.has(key)) {
      const axes = this.upload(axisCells(n, frame.size * k));
      frame.axes.set(key, { axes });
      frame.buffers.push(axes);
    }
    const entry = frame.axes.get(key);
    if (entry.input !== input) {
      entry.input = input;
      entry.group = this.bind(this.sample, [[0, this.opticsUniform], [1, input.coverage], [2, input.materials],
        [3, this.curves], [4, frame.pixels], [5, frame.brightness], [8, entry.axes]]);
    }
    return entry.group;
  }

  async dispatch(pipeline, group, frame, output, read) {
    const encoder = this.device.createCommandEncoder();
    const pass = encoder.beginComputePass();
    pass.setPipeline(pipeline);
    pass.setBindGroup(0, group);
    const groups = Math.ceil(frame.size / 8);
    pass.dispatchWorkgroups(groups, groups);
    pass.end();
    encoder.copyBufferToBuffer(output, 0, frame.staging, 0, frame.bytes);
    this.device.queue.submit([encoder.finish()]);
    await frame.staging.mapAsync(GPUMapMode.READ);
    try { return read(frame.staging.getMappedRange()); }
    finally { frame.staging.unmap(); }
  }

  render(cov, materials, pose, opts) {
    return this.checked(async () => {
      const { T, device } = this;
      const input = this.prepare(cov, materials);
      const frame = this.resize(opts.size);
      const group = this.sampleGroup(frame, input, cov.n, opts.k);
      device.queue.writeBuffer(this.opticsUniform, 0, opticsUniform(T, cov.n, materials.length, pose, opts));
      const brightness = await this.dispatch(this.sample, group, frame, frame.brightness, range => new Float32Array(range.slice(0)));
      const patches = replayBoundaries(T, cov, materials, pose, opts, brightness);
      const level = readExposure(brightness);
      const profile = lampTone(opts.tone ?? null), power = profile?.power ?? 1;
      const gain = .85 / Math.max(level, 1e-6) * 2 ** ((opts.exposure || 0) + (profile?.stops ?? 0));
      const hub = T.c.HUB_MM, edge = opts.edge ?? T.c.EDGE_MM, fill = opts.paper ? 255 : 0;
      const tone = new ArrayBuffer(32);
      new Uint32Array(tone)[0] = opts.size;
      new Float32Array(tone).set([gain, hub, edge], 1);
      new Uint32Array(tone)[4] = opts.paper ? 0xffffffff : 0xff000000;
      new Float32Array(tone)[5] = power;
      device.queue.writeBuffer(this.toneUniform, 0, tone);
      const rgba = await this.dispatch(this.encode, frame.encodeGroup, frame, frame.rgba,
        range => new Uint8ClampedArray(range.slice(0)));
      for (const { i, r, R, G, B } of patches) {
        rgba.fill(0, i * 4, i * 4 + 4);
        writeLampPixel(rgba, i, r, R, G, B, gain, hub, edge, fill, toneEncoding(power));
      }
      return { rgba, level, unknown: input.unknown, corrected: patches.length };
    });
  }
}
