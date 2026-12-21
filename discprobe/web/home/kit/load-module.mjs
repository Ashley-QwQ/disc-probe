const modules = new Map();
// A failed module URL stays in the browser's module map for this page: later tries need a fresh URL.
const failedURLs = new Set();
let retryNumber = 0;
const RETRY_PAUSE_MS = 300;

function freshURL(url) {
  const retry = new URL(url);
  retry.searchParams.set('_dp_retry', `${Date.now()}-${++retryNumber}`);
  return retry;
}

async function importWithRetry(url) {
  if (!failedURLs.has(url.href)) {
    try {
      return await import(url.href);
    } catch {
      failedURLs.add(url.href);
      // A dropped connection is usually gone a moment later.
      await new Promise(resolve => setTimeout(resolve, RETRY_PAUSE_MS));
    }
  }
  try {
    return await import(freshURL(url).href);
  } catch (cause) {
    throw Object.assign(new Error(`Could not load ${url.pathname}`, {cause}), {
      code: 'module_load_failed',
      detail: String(cause),
    });
  }
}

export async function loadModule(specifier, from, {quiet = false} = {}) {
  const url = new URL(specifier, from);
  // Reuse the same module instance after retry, including for simultaneous callers.
  let loading = modules.get(url.href);
  if (!loading) {
    loading = importWithRetry(url);
    modules.set(url.href, loading);
    // A failure is not kept: the next call (a click, a page step) tries the network again.
    loading.catch(() => { if (modules.get(url.href) === loading) modules.delete(url.href); });
  }
  try {
    return await loading;
  } catch (error) {
    if (!quiet) globalThis.window?.dispatchEvent(new CustomEvent('dp-module-load-error', {detail: error}));
    throw error;
  }
}
