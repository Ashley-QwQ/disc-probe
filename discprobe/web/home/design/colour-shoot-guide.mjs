import {flashDistance, IPHONE_OFFSET, phoneAxes, PHOTO_GRID_HALF_MM} from './phone-placement.mjs';
import {tiltAngle} from './lamp-controls.mjs';

const DOCS = 'https://github.com/Ashley-QwQ/disc-probe/blob/main/docs/';
const WORDS = {
  zh: {
    title:'怎么看、怎么拍', figure:'对准纸俯视示意', twelve:'12 点箭头', lens:'1× 镜头', flash:'闪光灯',
    light:'关掉室内灯，只用手机闪光灯。观看时可把手机手电放在眼睛旁边。',
    place:h=>`数据面朝上放进对准纸的圆里，12 点箭头对齐，让 1× 镜头在十字上方、闪光灯在标点上方，${h ? `镜头离桌面 ${h} cm` : '高度按设计时的设置'}。`,
    turn:'按图中的箭头转动手机。闪光灯点如果被盘挡住，先用两侧的小线对齐。',
    phoneTop:'手机顶端',
    unknown:'旧作品只存了距离。图中按 iPhone 17 Pro 的角度画，请以实际的镜头和闪光灯对齐为准。',
    print:'在源码目录运行下面的命令，生成适合这个闪光灯位置的对准纸。',
    tilt:'拍照时保持手机和盘面平行。手持观察时，慢慢倾斜盘，避开倒影来找颜色。',
    pose:'颜色只在设计机位附近接近预览，挪动手机或转盘时颜色会变。',
    mono:'黑白图用暗处的小光源观察即可。',
    colourDoc:'彩色刻图说明和对准纸', learn:'光盘怎么变成图',
  },
  en: {
    title:'Viewing and photographing colour', figure:'Placement sheet viewed from above', twelve:'12 o’clock arrow', lens:'1× main lens', flash:'Flash',
    light:'Switch off the room lights and use only the phone flash. For viewing by eye, hold the phone torch beside your eyes.',
    place:h=>`Set the disc data-side up in the placement sheet circle, line up its 12 o’clock arrow, and place the 1× lens above the cross and the flash above the dot. ${h ? `Keep the lens ${h} cm above the table.` : 'Use the shooting height chosen in the design.'}`,
    turn:'Turn the phone as shown by the arrow. If the disc covers the flash dot, use the marks at either side to line it up.',
    phoneTop:'Phone top',
    unknown:'This older work only saved the distance. The figure assumes the iPhone 17 Pro turn. Line up the actual lens and flash with the marks.',
    print:'Run this command from the source folder to make the matching placement sheet.',
    tilt:'Keep the phone parallel to the disc for the photo. To view it by hand, slowly tilt the disc away from reflections until the colours show.',
    pose:'Colours match the preview most closely near the design position. They shift if you move the phone or turn the disc.',
    mono:'For black-and-white pictures, a small light in a dark room is enough.',
    colourDoc:'Colour guide and placement sheet', learn:'How a disc becomes a picture',
  },
};

function placementFigure(w, setup) {
  const lens = Number.isFinite(setup.lensOffset) ? setup.lensOffset : 28.45;
  const distance = flashDistance(setup.phoneFlash);
  const flash = distance ? lens + distance : Number.isFinite(setup.flashOffset) ? setup.flashOffset : 76.39;
  const custom = distance || setup.directionUnknown;
  if (custom) return customFigure(w, lens, flash, distance ? setup.phoneFlash : IPHONE_OFFSET);

  return `<svg viewBox="-78 -103 252 169" role="img" aria-label="${w.figure}">
    <g fill="none" stroke="currentColor" stroke-width="1.4">
      <circle r="60"/><circle r="7.5"/>
      <path d="M0 -82v15m-4 -4 4 4 4 -4M0 -55v13m-4 -9 4 -4 4 4"/>
      <path d="M-70 ${-lens}H62 M0 ${-lens-7}v14" stroke-dasharray="3 3"/>
      <path d="M-6 ${-lens}H6 M0 ${-lens-6}v12 M2 ${-flash}H12L38 -90H72 M62 ${-lens}L69 -23H72"/>
      <circle cy="${-flash}" r="2.6" fill="currentColor"/>
      <path d="M7 -53H72"/>
    </g>
    <g fill="currentColor">
      <text x="76" y="-86">${w.flash}</text>
      <text x="76" y="-49">${w.twelve}</text>
      <text x="76" y="-19">${w.lens}</text>
    </g>
  </svg>`;
}

function customFigure(w, lens, flash, offset) {
  const {right,top} = phoneAxes(offset);
  const [gx,gy] = PHOTO_GRID_HALF_MM;
  const point = (x,y) => `${Number(x.toFixed(2))} ${Number(y.toFixed(2))}`;
  const grid = (spacing, across, along) => [-spacing,spacing].map(d => {
    const x = d*across[0], y = lens+d*across[1];
    // Draw only the section that crosses the disc. The printable lines continue past its rim.
    const middle = -(x*along[0]+y*along[1]);
    const half = Math.sqrt(60**2-(x**2+y**2-middle**2));
    if (!Number.isFinite(half)) return '';
    const at = t => point(x+t*along[0], -(y+t*along[1]));
    return `M${at(middle-half)}L${at(middle+half)}`;
  }).join('');
  const arrow = (across,up) => point(115+across*right[0]+up*top[0], 25-across*right[1]-up*top[1]);
  const witness = flash < 63 ? `M-69 ${-flash}h8 M61 ${-flash}h8` : '';
  return `<svg viewBox="-78 -103 252 169" role="img" aria-label="${w.figure}, ${w.phoneTop}">
    <g fill="none" stroke="currentColor" stroke-width="1.4">
      <path d="${grid(gx,top,right)}${grid(gy,right,top)}" stroke-dasharray="5 3" opacity=".6"/>
      <circle r="60"/><circle r="7.5"/>
      <path d="M0 -82v15m-4 -4 4 4 4 -4 M0 -60V-${lens}" stroke-dasharray="3 3"/>
      <path d="M-6 ${-lens}H6 M0 ${-lens-6}v12 M2 ${-flash}H12L38 -90H72 M7 -53H72 M7 ${-lens}H72 ${witness}"/>
      <circle cy="${-flash}" r="2.6" fill="currentColor"/>
      <path d="M${arrow(0,-15)}L${arrow(0,15)} M${arrow(-4,8)}L${arrow(0,15)}L${arrow(4,8)}"/>
    </g>
    <g fill="currentColor">
      <text x="76" y="-86">${w.flash}</text>
      <text x="76" y="-49">${w.twelve}</text>
      <text x="76" y="${-lens+4}">${w.lens}</text>
      <text x="115" y="53" text-anchor="middle">${w.phoneTop}</text>
    </g>
  </svg>`;
}

const GRATING = {
  zh: {
    title: '怎么看光栅盘', figure: '数据面俯视图：12 点在上方，十字是眼位，圆点是灯位，虚线是摇盘轴。',
    up: '让数据面朝向眼睛。把盘上的 12 点箭头朝上。',
    horizontal: (left, mm) => `向${left ? '左' : '右'} ${mm} mm`,
    vertical: (down, mm) => `向 ${down ? 6 : 12} 点 ${mm} mm`,
    at: parts => parts.length ? `从盘心${parts.join('、')} ` : '盘心正上方',
    eye: (distance, at, z) => `眼睛离盘心 ${distance} mm。盘放平。${at}就是眼位。眼睛比盘面高 ${z} mm。`,
    lamp: (azimuth, at, z) => `用一盏小灯。从 12 点顺时针数 ${azimuth}° 找灯的方向。${at}就是灯位。灯比盘面高 ${z} mm。`,
    x: '头和灯保持不动。以穿过盘心、连接 9 点和 3 点的轴摇盘。正角度时，抬起 12 点这一边。',
    y: '头和灯保持不动。以穿过盘心、连接 6 点和 12 点的轴摇盘。正角度时，压低 3 点这一边。',
    order: '从小角度慢慢摇到大角度，依次看这些图。角度是模型估计。',
    frame: i => `第 ${i} 张`,
  },
  en: {
    title: 'Viewing the grating disc', figure: 'Data-side plan view. Twelve o’clock is at the top, the cross marks the eye, the dot marks the lamp and the dashed line marks the tilt axis.',
    up: 'Face the data side. Point the disc’s 12 o’clock arrow up.',
    horizontal: (left, mm) => `${mm} mm to the ${left ? 'left' : 'right'}`,
    vertical: (down, mm) => `${mm} mm towards ${down ? 6 : 12} o’clock`,
    at: parts => parts.length ? `${parts.join(' and ')} from the centre` : 'directly above the centre',
    eye: (distance, at, z) => `Keep your eye ${distance} mm from the centre. With the disc flat, position your eye ${at}. Keep your eye ${z} mm above the disc.`,
    lamp: (azimuth, at, z) => `Use one small lamp. Find its direction ${azimuth}° clockwise from 12 o’clock. Set it ${at}. Keep it ${z} mm above the disc.`,
    x: 'Keep your head and lamp still. Rock the disc around the 9–3 o’clock axis through the centre. For positive angles, lift the 12 o’clock edge.',
    y: 'Keep your head and lamp still. Rock the disc around the 6–12 o’clock axis through the centre. For positive angles, lower the 3 o’clock edge.',
    order: 'Rock slowly from the lowest angle to the highest to see the pictures in this order. The angles are model estimates.',
    frame: i => `Picture ${i}`,
  },
};

const escapeText = value => String(value).replace(/[&<>]/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;'}[c]));
const vector = value => Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);

function gratingGuide(view, lang, open) {
  const {axis, camera_mm: camera, flash_mm: flash, views} = view;
  if (!['x', 'y'].includes(axis) || !vector(camera) || !vector(flash) ||
      !Array.isArray(views) || !views.every(item => Number.isFinite(item?.angle_deg))) return '';
  const w = GRATING[lang] ?? GRATING.zh;
  const fmt = value => Math.round(value).toLocaleString(lang);
  // A direction that rounds to 0 mm is left out ("0 mm to the right" reads as an instruction to move).
  const position = ([x, y, z]) => [w.at([Math.round(x) ? w.horizontal(x < 0, fmt(Math.abs(x))) : null,
    Math.round(y) ? w.vertical(y < 0, fmt(Math.abs(y))) : null].filter(Boolean)), fmt(z)];
  const [x, y] = camera, [lx, ly] = flash;
  const azimuth = (Math.round(Math.atan2(lx, ly) * 180 / Math.PI) + 360) % 360;
  const left = Math.min(-70, x-10, lx-10), right = Math.max(70, x+10, lx+10);
  const top = Math.min(-70, -y-10, -ly-10), bottom = Math.max(70, 10-y, 10-ly);
  const frames = views.map((item, i) => ({...item, frame: i+1})).sort((a, b) => a.angle_deg-b.angle_deg);
  return `<details class="colour-shoot-guide grating-shoot-guide" ${open ? 'open' : ''}>
    <summary>${w.title}</summary>
    <svg viewBox="${left} ${top} ${right-left} ${bottom-top}" role="img" aria-label="${w.figure}">
      <g fill="none" stroke="currentColor" stroke-width="1.4">
        <circle r="60"/><circle r="7.5"/>
        <path d="${axis === 'x' ? 'M-60 0H60' : 'M0 -60V60'}" stroke-dasharray="4 3"/>
        <path d="M0 -44v-9m-3 3 3 -3 3 3"/>
        <path d="M${x-4} ${-y}h8 M${x} ${-y-4}v8"/>
        <circle cx="${lx}" cy="${-ly}" r="2.6" fill="currentColor"/>
      </g>
    </svg>
    <ol>
      <li>${w.up}</li>
      <li class="grating-guide-eye">${w.eye(fmt(Math.hypot(...camera)), ...position(camera))}</li>
      <li class="grating-guide-lamp">${w.lamp(fmt(azimuth), ...position(flash))}</li>
      <li class="grating-guide-motion">${w[axis]}</li>
    </ol>
    <p>${w.order}</p>
    <ol class="grating-guide-order">${frames.map(item =>
      `<li>${w.frame(item.frame)} · ${tiltAngle(item.angle_deg)} · ${escapeText(item.picture ?? '')}</li>`).join('')}</ol>
  </details>`;
}

export function colourShootGuide(setup, lang, open = false) {
  if (!setup) return '';
  if (setup.grating) return gratingGuide(setup.grating, lang, open);
  const w = WORDS[lang] ?? WORDS.zh;
  const height = Number.isFinite(setup.height) ? setup.height.toLocaleString(lang) : null;
  const suffix = lang === 'en' ? '.md' : '.zh.md';
  const lesson = new URL(`../learn/how-disc-images-work${lang === 'en' ? '' : '.zh'}.html`,import.meta.url).href;
  const offset = flashDistance(setup.phoneFlash) ? setup.phoneFlash.join(',') : null;
  const steps = [w.light,w.place(height)];
  if (offset) steps.push(w.turn);
  if (setup.directionUnknown) steps.push(w.unknown);
  steps.push(w.tilt,w.pose,w.mono);
  const print = offset ? `<p>${w.print} <code>python tools/make_rulers.py --flash-offset=${offset} --out rulers</code></p>` : '';
  return `<details class="colour-shoot-guide" ${open ? 'open' : ''}>
    <summary>${w.title}</summary>
    ${placementFigure(w, setup)}
    <ol>${steps.map(text=>`<li>${text}</li>`).join('')}</ol>${print}
    <p><a href="${DOCS}colour${suffix}" target="_blank" rel="noopener">${w.colourDoc}</a>
    <a href="${lesson}" target="_blank" rel="noopener">${w.learn}</a></p>
  </details>`;
}

export function mountColourShootStyles() {
  const href = new URL('./colour-shoot-guide.css', import.meta.url).href;
  if (document.querySelector('link[data-colour-shoot-style]')) return;
  const css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = href;
  css.dataset.colourShootStyle = '';
  document.head.append(css);
}
