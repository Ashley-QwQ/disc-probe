export function countdownText(seconds) {
  if (!Number.isFinite(seconds)) return '';
  const whole = Math.max(0, Math.ceil(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
}

// A tick runs at most 15 % fast or slow, so what is left can only make up that share of itself. A bigger
// difference would still be there at the end: show the right number at once. The few seconds keep an estimate
// that wavers near the end from making the number jump about.
const PACE_MS = 150, SLACK_S = 3;

// Clocks with a job running. A page in the background gets a timer once a second, then once a minute, so each
// is put right the moment the page is seen again.
const running = new Set();
let watching = false;
function watchPage() {
  if (watching || !globalThis.document?.addEventListener) return;
  watching = true;
  document.addEventListener('visibilitychange', () => { if (!document.hidden) for (const sync of running) sync(); });
}

// The estimate can revise the pace, while each visible tick still counts down by one.
export function countdown(show) {
  let seconds = null, deadline = 0, timer;
  const left = () => (deadline - performance.now()) / 1000;
  const lost = () => Math.abs(seconds - left()) > Math.max(0, left()) * PACE_MS / 1000 + SLACK_S;
  function schedule() {
    clearTimeout(timer);
    if (seconds <= 0) return;
    const delay = 1000 - Math.max(-PACE_MS, Math.min(PACE_MS, (seconds - left()) * 25));
    timer = setTimeout(() => {
      seconds--;
      if (lost()) seconds = Math.max(0, Math.ceil(left()));
      show(seconds);
      schedule();
    }, delay);
  }
  function sync() {
    if (seconds === null) return;
    const now = Math.max(0, Math.ceil(left()));
    if (now !== seconds) show(seconds = now);
    schedule();
  }
  return {
    estimate(eta) {
      if (!Number.isFinite(eta)) return;
      deadline = performance.now() + Math.max(0, eta) * 1000;
      running.add(sync); watchPage();
      if (seconds !== null) {
        // Ran out but the job goes on (e.g. geometry adds correction points): start again from the new estimate,
        // or the clock sits at 0:00 for the rest of the job.
        if (seconds <= 0 ? eta >= 1 : lost()) sync();
        return;
      }
      if (timer !== undefined) return;
      // The first job snapshot may replay several estimates at once. Start from the latest one.
      timer = setTimeout(() => {
        seconds = Math.max(0, Math.ceil(left()));
        show(seconds);
        schedule();
      }, 0);
    },
    clear() {
      clearTimeout(timer);
      running.delete(sync);
      timer = undefined;
      seconds = null;
      show(null);
    },
  };
}
