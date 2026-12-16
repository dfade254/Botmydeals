import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import api, { cleanName, cleanUrl } from '../src/index.js';

const env = {
  LIVEKIT_URL: 'wss://example.livekit.cloud',
  LIVEKIT_API_KEY: 'APIkey123',
  LIVEKIT_API_SECRET: 'secret-secret-secret-secret-secret',
  BUBBLE_SHARED_SECRET: 'bubble-shared-secret-value',
  DEMO_PASSCODE: 'letmein',
  ALLOWED_ORIGINS: 'https://dispohype.com',
};

const post = (path, body, headers = {}) => api.fetch(new Request('https://w.test' + path, {
  method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body),
}), env);

function verify(token, secret) {
  const [h, p, s] = token.split('.');
  const expect = createHmac('sha256', secret).update(h + '.' + p).digest('base64url');
  assert.equal(s, expect, 'signature must verify with the API secret');
  return { header: JSON.parse(Buffer.from(h, 'base64url')), payload: JSON.parse(Buffer.from(p, 'base64url')) };
}

test('Bubble token: rejects missing or wrong shared secret', async () => {
  const body = { room: 'evt-1', user_id: 'u1', role: 'host' };
  assert.equal((await post('/api/token', body)).status, 401);
  assert.equal((await post('/api/token', body, { Authorization: 'Bearer nope' })).status, 401);
});

test('Bubble token: host gets publish grant, signed HS256, short TTL', async () => {
  const r = await post('/api/token',
    { room: 'evt-1700000000000x1', user_id: '1700000000000x123', name: 'Dana', role: 'host', avatar_url: '//s3.amazonaws.com/a.png' },
    { Authorization: 'Bearer ' + env.BUBBLE_SHARED_SECRET });
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.equal(j.url, env.LIVEKIT_URL);
  const { header, payload } = verify(j.token, env.LIVEKIT_API_SECRET);
  assert.equal(header.alg, 'HS256');
  assert.equal(payload.iss, env.LIVEKIT_API_KEY);
  assert.equal(payload.sub, '1700000000000x123');
  assert.equal(payload.name, 'Dana');
  assert.equal(payload.video.room, 'evt-1700000000000x1');
  assert.equal(payload.video.canPublish, true);
  assert.equal(payload.video.canUpdateOwnMetadata, false);
  assert.equal(payload.attributes.role, 'host');
  assert.deepEqual(JSON.parse(payload.metadata), { avatar: 'https://s3.amazonaws.com/a.png', role: 'host' });
  assert.ok(payload.exp - payload.nbf <= 620);
});

test('Bubble token: viewer cannot publish', async () => {
  const r = await post('/api/token', { room: 'evt-1', user_id: 'u2', name: 'V', role: 'viewer' },
    { Authorization: 'Bearer ' + env.BUBBLE_SHARED_SECRET });
  const { payload } = verify((await r.json()).token, env.LIVEKIT_API_SECRET);
  assert.equal(payload.video.canPublish, false);
  assert.equal(payload.video.canSubscribe, true);
  assert.equal(payload.video.canPublishData, false);
});

test('Bubble token: validates room, user id and role', async () => {
  const auth = { Authorization: 'Bearer ' + env.BUBBLE_SHARED_SECRET };
  assert.equal((await post('/api/token', { room: 'bad room!', user_id: 'u', role: 'host' }, auth)).status, 400);
  assert.equal((await post('/api/token', { room: 'r', user_id: '', role: 'host' }, auth)).status, 400);
  assert.equal((await post('/api/token', { room: 'r', user_id: 'u', role: 'admin' }, auth)).status, 400);
});

test('Demo token: needs the passcode and only allows host/viewer', async () => {
  assert.equal((await post('/api/demo-token', { room: 'r', role: 'host', passcode: 'x' })).status, 401);
  assert.equal((await post('/api/demo-token', { room: 'r', role: 'cohost', passcode: 'letmein' })).status, 400);
  const r = await post('/api/demo-token', { room: 'r', role: 'host', name: 'H', passcode: 'letmein' });
  assert.equal(r.status, 200);
  const { payload } = verify((await r.json()).token, env.LIVEKIT_API_SECRET);
  assert.match(payload.sub, /^demo-host-/);
});

test('Demo token: disabled when DEMO_PASSCODE is unset', async () => {
  const r = await api.fetch(new Request('https://w.test/api/demo-token', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"room":"r","passcode":""}' }),
  { ...env, DEMO_PASSCODE: '' });
  assert.equal(r.status, 404);
});

test('CORS only for allowed origins', async () => {
  const ok = await api.fetch(new Request('https://w.test/api/demo-token', { method: 'OPTIONS', headers: { Origin: 'https://dispohype.com' } }), env);
  assert.equal(ok.headers.get('Access-Control-Allow-Origin'), 'https://dispohype.com');
  const bad = await api.fetch(new Request('https://w.test/api/demo-token', { method: 'OPTIONS', headers: { Origin: 'https://evil.example' } }), env);
  assert.equal(bad.headers.get('Access-Control-Allow-Origin'), null);
});

test('sanitisers', () => {
  assert.equal(cleanName('  <b>Dana</b>‮  '), 'bDana/b');
  assert.equal(cleanName('x'.repeat(80)).length, 40);
  assert.equal(cleanUrl('javascript:alert(1)'), '');
  assert.equal(cleanUrl('http://a.com/x.png'), '');
  assert.equal(cleanUrl('//cdn.bubble.io/x.png'), 'https://cdn.bubble.io/x.png');
});
