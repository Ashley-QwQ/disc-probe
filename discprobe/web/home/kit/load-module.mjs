const modules = new Map();
let retryNumber = 0;

async function importWithRetry(url) {
  try {
    return await import(url.href);
  } catch {
    // A failed module URL stays in the browser's module map for this page.
    const retry = new URL(url);
    retry.searchParams.set('_dp_retry', `${Date.now()}-${++retryNumber}`);
    try {
      return await import(retry.href);
    } catch (cause) {
      throw Object.assign(new Error(`Could not load ${url.pathname}`, {cause}), {
        code: 'module_load_failed',
        detail: String(cause),
      });
    }
  }
}

export async function loadModule(specifier, from, {quiet = false} = {}) {
  const url = new URL(specifier, from);
  // Reuse the same module instance after retry, including for simultaneous callers.
  if (!modules.has(url.href)) modules.set(url.href, importWithRetry(url));
  try {
    return await modules.get(url.href);
  } catch (error) {
    if (!quiet) globalThis.window?.dispatchEvent(new CustomEvent('dp-module-load-error', {detail: error}));
    throw error;
  }
}
