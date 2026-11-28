import placement from './phone-placement.json' with {type:'json'};

export const IPHONE_OFFSET = placement.iphone17pro;
export const PHOTO_GRID_HALF_MM = placement.photo_grid_half_mm;

export function flashDistance(offset) {
  return Array.isArray(offset) && offset.length === 2 && offset.every(Number.isFinite)
    ? Math.hypot(...offset) : null;
}

// The shared matrices give the phone axes after turning the flash to 12 o'clock, with y up.
export function phoneAxes(offset) {
  const [x,y] = offset, distance = Math.hypot(x,y);
  return Object.fromEntries(Object.entries(placement.axes_from_flash).map(([axis,matrix]) =>
    [axis,matrix.map(([a,b])=>(a*x+b*y)/distance)]));
}
