// The start guide's pictures. The drive, the hand with the phone and the disc are renders of the same models as the
// lobby's (guide.css: one file per theme); what is on a disc is drawn here, over the render.
const n = v => +v.toFixed(1);
const ring = (R, r) => `M${-R} 0a${R} ${R} 0 1 0 ${2 * R} 0a${R} ${R} 0 1 0 ${-2 * R} 0M${-r} 0a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;

// a disc 120 mm across with something on its data area
const discFace = art => `<path class="ga-disc" fill-rule="evenodd" d="${ring(60, 7.5)}"/><path class="ga-hub" fill-rule="evenodd" d="${ring(22, 7.5)}"/>${art}<circle class="ga-rim" r="60"/>`;
// what is on each disc
function checkPattern() {                     // rings of blocks, as on the real check disc (data/check_target_features.png)
  let seed = 11, d = "";
  const next = () => (seed = seed * 1103515245 + 12345 & 0x7fffffff) / 0x7fffffff;
  const at = (r, a) => `${n(r * Math.cos(a))} ${n(r * Math.sin(a))}`;
  for (const [r, R] of [[27, 33], [35.5, 42.5], [45, 54]])
    for (let a = 0; a < 6.1;) {
      const b = Math.min(a + .1 + .28 * next(), 6.2);
      d += `M${at(r, a)}L${at(R, a)}A${R} ${R} 0 0 1 ${at(R, b)}L${at(r, b)}A${r} ${r} 0 0 0 ${at(r, a)}Z`;
      a = b + .09 + .16 * next();
    }
  return `<path class="ga-blocks" d="${d}"/>`;
}
const HEAD = "M-11 41L-9 23L2 30Q10 27 18 30L29 23L31 41Q31 57 10 57Q-11 57 -11 41Z";
// a cat asleep round the hole: the stand-in for the person's own picture
const cat = id => `<defs><linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="-56" x2="56">${[0, 1, 2, 3, 4].map(i => `<stop class="wm-g${i}" offset="${i * 25}%"/>`).join("")}</linearGradient></defs>
  <g fill="url(#${id})"><path fill-rule="evenodd" d="${ring(56, 25)}"/>
  <path class="ga-cut-line" d="M-13 -55Q-10 -47 -13 -39M0 -56Q3 -47 0 -38M13 -55Q15 -46 12 -38"/>
  <path class="ga-cut-line" d="M53 -14Q34 -20 28 -3Q25 9 36 18"/>
  <path class="ga-gap" d="M-50 8Q-45 34 -20 47"/><path class="ga-tail" stroke="url(#${id})" d="M-50 8Q-45 34 -20 47"/>
  <path class="ga-head" d="${HEAD}"/></g>
  <path class="ga-cut-line" d="M-4 39Q0 44 5 39M15 39Q19 44 24 39M7 46L10 48.500L13 46"/>`;

// `size` is that of the render in px; `m` puts a disc drawn in mm onto the disc in the render
const onDisc = (m, art) => `<g transform="matrix(${m})"><path class="ga-hub" fill-rule="evenodd" d="${ring(22, 7.5)}"/>${art}</g>`;
const pic = (name, size = "1 1", art = "") => `<svg class="ga ga-pic" data-pic="${name}" viewBox="0 0 ${size}" aria-hidden="true" focusable="false">${art}</svg>`;

// 1: the drive with a disc on its tray (the lobby's own picture of it)
const measure = () => pic("drive");
// 2: how to photograph the check disc. Straight down the flash comes back into the lens and the pattern stays dark;
// with the disc tilted it goes past. Coordinates are px of the two renders, which share one camera.
const onPhone = art => `<g transform="matrix(4.16 -.882 1.528 2.409 468 170) scale(.47)">${discFace(art)}</g>`;
const SHOTS = {
  flat: onDisc("3.133 1.809 3.133 -1.809 675.4 612.9", "") + onPhone(`<circle class="ga-glare" cx="30" cy="-6" r="19"/>`)
    + `<path class="ga-ray ga-halo" d="M765 250V596M796 600V262M796 262l-13 26M796 262l13 26"/><path class="ga-ray" d="M765 250V596M796 600V262M796 262l-13 26M796 262l13 26"/>`
    + `<path class="ga-wrong" d="M96 520L256 700M256 520L96 700"/>`,
  tilted: onDisc("2.84 .728 2.84 -2.89 673.2 613.3", checkPattern()) + onPhone(checkPattern())
    + `<ellipse class="ga-sight" cx="675.4" cy="612.9" rx="266" ry="153.6"/><path class="ga-sight" d="M675 613H980"/><path class="ga-line" d="M966 613A291 291 0 0 0 947 510"/>`
    + `<path class="ga-ray ga-halo" d="M785 250V570L590 436M590 436l28 5M590 436l14 25"/><path class="ga-ray" d="M785 250V570L590 436M590 436l28 5M590 436l14 25"/>`
    + `<path class="ga-right-mark" d="M88 620L150 690L262 528"/>`,
};
const check = words => `<div class="sg-pair">${Object.keys(SHOTS).map(k => `<figure>${pic(k, "968 823", SHOTS[k])}<figcaption>${words[k]}</figcaption></figure>`).join("")}</div>`;
// 3: the picture
const picture = () => pic("disc", "1171 730", onDisc("8.862 0 0 5.117 585.8 360.7", cat("ga-cat")));
export const stepArt = {measure, check, picture};

// How to look: the torch beside the eye, the disc a metre off and a little askew, so the lamp's reflection goes past.
export function lookArt(words) {
  const text = (x, y, s, anchor = "start") => `<text x="${x}" y="${y}" text-anchor="${anchor}">${s.replace(/[&<]/g, c => c === "&" ? "&amp;" : "&lt;")}</text>`;
  return `<svg class="ga ga-look" viewBox="0 0 600 330" role="img" aria-label="${words.label.replace(/[&"<]/g, "")}">
    <path class="ga-light" d="M152 121L470 71L429 236Z"/>
    <path class="ga-left" d="M22 250V212Q22 196 40 190L62 182V166Q34 150 36 108Q40 58 88 58Q128 60 130 98L144 124Q146 130 136 132L134 150Q132 164 116 164L104 163V184L128 194Q146 202 146 222V250"/>
    <path class="ga-line" d="M110 101Q118 95 126 101"/><circle class="ga-dot" cx="120" cy="103" r="3"/>
    <path class="ga-right" d="M72 250L64 168Q63 152 74 144L90 130H113L99 160L110 250"/>
    <path class="ga-top" d="M84 115H150V127H84Z"/><path class="ga-lamp" d="M146 115H152V127H146Z"/>
    <rect class="ga-right" x="86" y="111" width="30" height="27" rx="7"/><path class="ga-line" d="M96 118H116M96 124.500H116M96 131H114"/>
    <path class="ga-sight" d="M130 104L440 150"/>
    <path class="ga-sight" d="M452 140L580 34M580 34l-13 4M580 34l-5 12"/>
    <g transform="translate(450 154) rotate(14) scale(.62 1.42)">${discFace(cat("ga-cat-look"))}</g>
    <path class="ga-turn" d="M506 226A44 88 14 0 1 452 252M452 252l12 -9M452 252l14 5"/>
    <path class="ga-line" d="M136 284H450M136 278v12M450 278v12"/>
    ${text(293, 314, words.distance, "middle")}${text(22, 40, words.torch)}${text(586, 24, words.glare, "end")}${text(600, 282, words.turn, "end")}
  </svg>`;
}
