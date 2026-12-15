// Play in the angle previews (grating, motion, holo text): the view sweeps to one end and back, and after three
// rounds it stops by itself where it began, so a preview left playing does not keep the page drawing.
export const SWEEP_MS = 160, SWEEP_ROUNDS = 3;
// at(): the view now (the person may move it meanwhile); show(view); done(): stopped by itself. Returns the timer.
export function sweep({ low, high, step = 1, at, show, done }) {
  const near = step / 3;
  let direction = 1, left = SWEEP_ROUNDS * 2 * Math.round((high - low) / step);
  const timer = setInterval(() => {
    const now = at();
    if (now >= high - near) direction = -1;
    if (now <= low + near) direction = 1;
    if (--left <= 0) clearInterval(timer);
    show(now + direction * step);
    if (left <= 0) done();
  }, SWEEP_MS);
  return timer;
}
