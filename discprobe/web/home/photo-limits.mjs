// discprobe/photo.py: PhotoStore.argv() and PhotoStore._guided('register').
export const MAX_READ_PHOTOS = 100;
export const MIN_RIM_CLICKS = 5, MAX_RIM_CLICKS = 64;

export function photosForRead(photos, picked = null) {
  return (picked ? photos.filter(photo => picked.has(photo)) : photos.slice(-MAX_READ_PHOTOS))
    .slice(-MAX_READ_PHOTOS);
}

export function addRimClick(clicks, point) {
  if (clicks.length >= MAX_RIM_CLICKS) return false;
  clicks.push(point);
  return true;
}
