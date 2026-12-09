// With this EV offset the visible, glare-free p98 in SHOW-F and FPCMP-B is
// 0.226 and 0.137 (photographed 0.223 and 0.139, relative to paper white).
const photo = { stops: -1.45, power: 1 };
const eye = { stops: -.75, power: 1.06 };

// The page's tone: eye by default; ?lampTone=photo, or ?lampTone=none for the model's own exposure.
export function pageTone(search = globalThis.location?.search) {
  const name = new URLSearchParams(search).get("lampTone");
  return name === "none" || name === "photo" ? name : "eye";
}

export function lampTone(name = pageTone()) {
  return name === "photo" ? photo : name === "eye" ? eye : null;
}

// The colour preview receives an sRGB PNG from the core. Compose the display
// curve with its transfer function, retaining any EV beyond the API's ±3 range.
export function toneBytes(power, stops) {
  const gain = 2 ** stops;
  return Uint8ClampedArray.from({ length: 256 }, (_, i) => {
    const v = i / 255, linear = v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
    const y = Math.min(1, linear * gain) ** power;
    return Math.round(255 * (y <= .0031308 ? 12.92 * y : 1.055 * y ** (1 / 2.4) - .055));
  });
}
