// Local workflow client. GETs read saved state; commands require an explicit caller.
import {hasCapability} from './handshake.mjs';

const query = new URLSearchParams(location.search);
export const mock = query.has('mock') || query.has('demo') || query.has('newdisc');
const token = query.get('token');
export const escapeHTML = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export async function request(path, payload, {keepalive = false} = {}) {
  const response = await fetch(path, {method: payload === undefined ? 'GET' : 'POST',
    headers: {...(token ? {'X-Discprobe-Token': token} : {}), ...(payload === undefined ? {} : {'Content-Type':'application/json'})},
    body: payload === undefined ? undefined : JSON.stringify(payload), keepalive});
  if (response.ok) return response.json();
  const data = await response.json().catch(() => null);
  throw responseError(response, data);
}
export const state = () => request('/api/state');
export const run = (payload) => request('/api/run', payload);
export const answer = (job, id, yes) => request(`/api/jobs/${job}/answer`, {id, yes});
export const cancel = (job) => request(`/api/jobs/${job}/cancel`, {});
export function responseError(response, data) {
  return Object.assign(new Error(data?.error || response.statusText || `HTTP ${response.status}`),
    {status: response.status, code: data?.code, detail: data?.detail, burnGate: data?.burn_gate});
}
export function events(onEvent, onError, {summary = false} = {}) {
  const params = new URLSearchParams();
  if (token) params.set('token', token);
  if (summary && hasCapability('job-event-cursor')) params.set('summary', '1');
  const source = new EventSource('/api/events' + (params.size ? '?' + params : ''));
  for (const type of ['activity','progress','geo_point','ask','answer','result','stopped','done','state','log','tray','cancelled','step','burn_result','verify_progress','burn_speed','erase_started','erase_progress','erase_result']) source.addEventListener(type, event => onEvent(JSON.parse(event.data)));
  source.addEventListener('error', event => { if (event.data) onEvent(JSON.parse(event.data)); });
  source.onerror = () => onError?.();
  return () => source.close();
}
export async function job(payload, onEvent = () => {}) {
  const {job: id} = await run(payload);
  onEvent({type:'started', job:id});
  return follow(id, onEvent);
}
// A job already running, maybe started before this page was (re)loaded: everything it has said so far,
// then what it says next, until it ends. Its result, or an error if it failed.
export async function follow(id, onEvent = () => {}) {
  if (hasCapability('job-event-cursor')) {
    let cursor = 0, failure, lastLine, transient = 0;
    for (;;) {
      let snapshot;
      try {
        snapshot = await request(`/api/jobs/${id}?after=${cursor}`);
        transient = 0;
      } catch (error) {
        if ((error?.status >= 400 && error?.status < 500) || ++transient > 5) throw error;
        await pause();
        continue;
      }
      // The legacy stream remains available for old cores and GUI previews.
      if (!Number.isInteger(snapshot.cursor)) break;
      for (const event of snapshot.events) {
        if (event.type === 'error' && event.message) failure = event;
        if (event.type === 'log' && event.text?.trim()) lastLine = event.text;
        onEvent(event);
      }
      cursor = snapshot.cursor;
      if (snapshot.more) continue;
      if (snapshot.exit !== null) return finish(snapshot, id, onEvent, failure, lastLine);
      await pause();
    }
  }
  return followLegacy(id, onEvent);
}

const pause = () => new Promise(resolve => setTimeout(resolve, 250));
function finish(snapshot, id, onEvent, failure, lastLine) {
  if (failure?.code === 'drive_busy') throw Object.assign(new Error(failure.message), {status:409, code:failure.code});
  if (snapshot.diagnostics) onEvent({type:'diagnostics', job:id, ...snapshot.diagnostics});
  if (snapshot.exit !== 0) throw Object.assign(new Error('Job failed (' + snapshot.exit + ').'), {
    status:422, result:snapshot.result, code:failure?.code, burnGate:failure?.burn_gate,
    original:failure?.message || snapshot.result?.reason || lastLine,
  });
  return snapshot.result;
}

async function followLegacy(id, onEvent) {
  const seen = new Set();
  const deliver = event => {
    if (event.job && event.job !== id) return;
    const key = JSON.stringify(event);
    if (!seen.has(key)) { seen.add(key); onEvent(event); }
  };
  const stop = events(deliver);
  try {
    // Snapshots recover fast completion and messages missed while SSE reconnects.
    for (;;) {
      const snapshot = await request(`/api/jobs/${id}`);
      snapshot.events.forEach(deliver);
      if (snapshot.exit !== null) {
        const failure = snapshot.events.findLast(event => event.type === 'error' && event.message);
        const lastLine = snapshot.events.findLast(event => event.type === 'log' && event.text?.trim())?.text;
        return finish(snapshot, id, onEvent, failure, lastLine);
      }
      await pause();
    }
  } finally { stop(); }
}
