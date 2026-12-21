// The page's HTTP client rides over dropped connections for reads, never for commands.
import assert from 'node:assert/strict';
import {test} from 'node:test';

globalThis.location = {search:''};
const {follow, isNetworkError, request} = await import('../discprobe/web/home/api.js');
const realFetch = globalThis.fetch, realTimeout = globalThis.setTimeout;
let clock = 0;

function scripted(replies) {
  const calls = [];
  globalThis.fetch = async (path, options) => {
    calls.push({path, method:options.method});
    const reply = replies.shift();
    if (reply instanceof Error) throw reply;
    return Response.json(reply.body, {status:reply.status ?? 200});
  };
  return calls;
}
const dropped = () => new TypeError('Failed to fetch');
// Pauses take no real time; the clock moves by the pause length so the outage window can be tested.
function fastTimers() {
  globalThis.setTimeout = (fn, ms) => { clock += ms ?? 0; return realTimeout(fn, 0); };
  Date.now = () => clock;
}
const realNow = Date.now;
function restore() {
  globalThis.fetch = realFetch;
  globalThis.setTimeout = realTimeout;
  Date.now = realNow;
}

test('network errors are told apart from HTTP errors', () => {
  assert.equal(isNetworkError(dropped()), true);
  assert.equal(isNetworkError(Object.assign(new TypeError('x'), {status:500})), false);
  assert.equal(isNetworkError(new SyntaxError('bad json')), false);
});

test('a GET is retried after a dropped connection', async () => {
  fastTimers();
  try {
    const calls = scripted([dropped(), dropped(), {body:{ok:1}}]);
    assert.deepEqual(await request('/api/state'), {ok:1});
    assert.equal(calls.length, 3);
  } finally { restore(); }
});

test('a GET gives up after three retries', async () => {
  fastTimers();
  try {
    const calls = scripted([dropped(), dropped(), dropped(), dropped(), {body:{}}]);
    await assert.rejects(request('/api/state'), TypeError);
    assert.equal(calls.length, 4);
  } finally { restore(); }
});

test('a POST is sent once even if the connection drops', async () => {
  fastTimers();
  try {
    const calls = scripted([dropped(), {body:{job:'j'}}]);
    await assert.rejects(request('/api/run', {action:'random'}), TypeError);
    assert.deepEqual(calls, [{path:'/api/run', method:'POST'}]);
  } finally { restore(); }
});

test('an HTTP error is not retried', async () => {
  fastTimers();
  try {
    const calls = scripted([{status:500, body:{error:'boom'}}, {body:{}}]);
    await assert.rejects(request('/api/state'), /boom/);
    assert.equal(calls.length, 1);
  } finally { restore(); }
});

const snapshot = (cursor, exit = null, events = []) => ({body:{cursor, events, more:false, exit, result:{done:cursor}}});

test('follow keeps polling through a short outage', async () => {
  fastTimers();
  try {
    // Two failed polls (each four tries) are about 3.4 s of outage: under the 10 s window.
    const calls = scripted([snapshot(1), ...Array(8).fill(0).map(dropped), snapshot(2, 0)]);
    assert.deepEqual(await follow('j1'), {done:2});
    assert.equal(calls.length, 10);
    assert.ok(calls.every(call => call.method === 'GET'));
  } finally { restore(); }
});

test('follow gives up when the outage lasts past ten seconds', async () => {
  fastTimers();
  try {
    scripted([snapshot(1), ...Array(100).fill(0).map(dropped)]);
    const start = clock;
    await assert.rejects(follow('j2'), TypeError);
    assert.ok(clock - start >= 10000 && clock - start < 15000, String(clock - start));
  } finally { restore(); }
});

test('follow still fails at once on an HTTP error', async () => {
  fastTimers();
  try {
    const calls = scripted([{status:404, body:{error:'no such job'}}]);
    await assert.rejects(follow('j3'), /no such job/);
    assert.equal(calls.length, 1);
  } finally { restore(); }
});

test('follow polls a long job once a second after the first five seconds', async () => {
  const delays = [];
  globalThis.setTimeout = (fn, ms) => { delays.push(ms); clock += ms ?? 0; return realTimeout(fn, 0); };
  Date.now = () => clock;
  try {
    const running = Array(30).fill(0).map((_, i) => snapshot(i + 1));
    scripted([...running, snapshot(31, 0)]);
    assert.deepEqual(await follow('j4'), {done:31});
    assert.deepEqual(delays.slice(0, 20), Array(20).fill(250));
    assert.ok(delays.slice(20).every(ms => ms === 1000), JSON.stringify(delays));
    assert.equal(delays.length, 30);
  } finally { restore(); }
});
