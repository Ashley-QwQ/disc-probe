// Local workflow client. GETs read saved state; commands require an explicit caller.
import {hasCapability} from './handshake.mjs';
import {withCores} from './cores.mjs';

const query = new URLSearchParams(location.search);
export const mock = query.has('mock') || query.has('demo') || query.has('newdisc');
const token = query.get('token');
export const escapeHTML = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// Reads ride over a dropped connection: a GET is retried after these pauses. A POST is sent once,
// because a command that reached the core before the connection dropped must not run twice.
const GET_RETRY_MS = [200, 500, 1000];
// fetch rejects with a TypeError only when no HTTP response arrived (or its body was cut off).
export const isNetworkError = error => error instanceof TypeError && error.status === undefined;
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
export async function request(path, payload, {keepalive = false} = {}) {
  const get = payload === undefined;
  for (let attempt = 0; ; attempt++) {
    try {
      return await send(path, payload, keepalive);
    } catch (error) {
      if (!get || attempt >= GET_RETRY_MS.length || !isNetworkError(error)) throw error;
      await wait(GET_RETRY_MS[attempt]);
    }
  }
}
async function send(path, payload, keepalive) {
  const response = await fetch(path, {method: payload === undefined ? 'GET' : 'POST',
    headers: {...(token ? {'X-Discprobe-Token': token} : {}), ...(payload === undefined ? {} : {'Content-Type':'application/json'})},
    body: payload === undefined ? undefined : JSON.stringify(payload), keepalive});
  if (response.ok) return response.json();
  const data = await response.json().catch(() => null);
  throw responseError(response, data);
}
export const state = () => request('/api/state');
export const run = (payload) => request('/api/run', withCores(payload));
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
    let cursor = 0, failure, lastLine;
    const outage = {since: null}, started = Date.now();
    for (;;) {
      const snapshot = await poll(`/api/jobs/${id}?after=${cursor}`, outage);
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
      await pause(pollDelay(started));
    }
  }
  return followLegacy(id, onEvent);
}

const pause = (ms = 250) => new Promise(resolve => setTimeout(resolve, ms));
// Short jobs answer quickly; a long one is polled once a second, a quarter of the connections.
export const FOLLOW_FAST_MS = 5000;
export const pollDelay = started => Date.now() - started < FOLLOW_FAST_MS ? 250 : 1000;
// A running job outlives a short network outage: keep polling for this long before giving up.
const FOLLOW_OUTAGE_MS = 10000;
async function poll(path, outage) {
  for (;;) {
    try {
      const snapshot = await request(path);
      outage.since = null;
      return snapshot;
    } catch (error) {
      if (!isNetworkError(error)) throw error;
      outage.since ??= Date.now();
      if (Date.now() - outage.since >= FOLLOW_OUTAGE_MS) throw error;
      await pause();
    }
  }
}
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
    const outage = {since: null}, started = Date.now();
    for (;;) {
      const snapshot = await poll(`/api/jobs/${id}`, outage);
      snapshot.events.forEach(deliver);
      if (snapshot.exit !== null) {
        const failure = snapshot.events.findLast(event => event.type === 'error' && event.message);
        const lastLine = snapshot.events.findLast(event => event.type === 'log' && event.text?.trim())?.text;
        return finish(snapshot, id, onEvent, failure, lastLine);
      }
      await pause(pollDelay(started));
    }
  } finally { stop(); }
}
