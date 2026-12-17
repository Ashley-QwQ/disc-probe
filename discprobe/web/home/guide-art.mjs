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
const SHOT_WORDS = {
  flat: {zh: "手机和盘平行，拍不出图案", en: "Phone flat over the disc"},
  tilted: {zh: "把盘朝自己斜 20–30°", en: "Tilt the disc 20–30° to you"},
};
// the pair is also on the photo page and the phone page; `cls` is the host's own class
export const shootPair = (lang, cls = "") => `<div class="sg-pair ${cls}">${Object.keys(SHOTS).map(k => `<figure>${pic(k, "968 823", SHOTS[k])}<figcaption>${SHOT_WORDS[k][lang === "en" ? "en" : "zh"]}</figcaption></figure>`).join("")}</div>`;
// 3: the picture
const picture = () => pic("disc", "1171 730", onDisc("8.862 0 0 5.117 585.8 360.7", cat("ga-cat")));
export const stepArt = {measure, check: shootPair, picture};

// How to look: the phone's torch beside the eye, the disc in the other hand, tilted so the torch's reflection goes past.
// Coordinates are px of the render; FREE is the part of the disc the thumb leaves uncovered.
const FREE = "M895 127L885 125L873 125L866 126L856 129L849 132L836 140L827 147L818 156L809 168L798 185L791 202L787 214L784 230L782 243L783 258L787 248L789 238L790 235L793 233L799 233L801 234L804 237L805 241L806 249L804 256L801 261L796 269L787 280L787 281L789 289L794 298L801 309L811 318L818 322L827 326L840 329L850 329L857 328L864 326L871 323L879 319L888 314L901 303L914 287L924 272L933 252L938 234L941 213L941 204L941 192L940 184L937 173L931 159L928 153L922 145L916 138L908 133L903 130Z";
export function lookArt(words) {
  const text = (x, y, s, anchor = "start") => `<text x="${x}" y="${y}" text-anchor="${anchor}">${s.replace(/[&<]/g, c => c === "&" ? "&amp;" : "&lt;")}</text>`;
  return `<svg class="ga ga-pic ga-look" data-pic="look" viewBox="0 -84 1020 800" role="img" aria-label="${words.label.replace(/[&"<]/g, "")}">
    <defs><clipPath id="ga-free"><path d="${FREE}"/></clipPath></defs>
    <g clip-path="url(#ga-free)">${onDisc("1.174 .4032 -.5922 1.652 861.2 226.9", cat("ga-cat-look"))}</g>
    <path class="ga-light" d="M478 180L872 125Q800 150 783 254Z"/>
    <path class="ga-ray ga-halo" d="M858 222L640 72M640 72l29 4M640 72l14 25"/><path class="ga-ray" d="M858 222L640 72M640 72l29 4M640 72l14 25"/>
    <path class="ga-turn" d="M936 128C1010 190 1000 320 930 420M930 420l2 -24M930 420l22 -12"/>
    <path class="ga-line" d="M401 -24H861M401 -34v20M861 -34v20"/>
    ${text(631, -44, words.distance, "middle")}${text(420, 140, words.torch)}${text(630, 54, words.glare, "middle")}${text(1014, 480, words.turn, "end")}
  </svg>`;
}
