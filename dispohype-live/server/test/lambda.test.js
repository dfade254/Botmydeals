import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { makeHandler, ec2Control } from '../lambda.mjs';

process.env.LIVEKIT_URL = 'wss://live.example.com';
process.env.LIVEKIT_API_KEY = 'APIk';
process.env.LIVEKIT_API_SECRET = 'secret-secret-secret-secret-secret';
process.env.BUBBLE_SHARED_SECRET = 'bubble-secret';
process.env.DEMO_PASSCODE = '';

// Lambda serves files from server/public (the build copies ../public there).
const pub = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'sdk');
mkdirSync(pub, { recursive: true });
writeFileSync(join(pub, 'dispohype-live.js'), '/* test */');

const ev = (method, path, body, headers = {}) => ({
  version: '2.0', rawPath: path, rawQueryString: '', requestContext: { http: { method } },
  headers: { host: 'abc.lambda-url.us-east-1.on.aws', 'content-type': 'application/json', ...headers },
  body: body ? Buffer.from(JSON.stringify(body)).toString('base64') : undefined, isBase64Encoded: !!body,
});

// Fake EC2: records calls and walks through states.
function fakeEc2(states) {
  const calls = [];
  class DescribeInstancesCommand { constructor(i) { this.k = 'describe'; this.i = i; } }
  class StartInstancesCommand { constructor(i) { this.k = 'start'; this.i = i; } }
  const ec2 = { async send(c) { calls.push(c.k); if (c.k === 'start') return {}; const s = states.length > 1 ? states.shift() : states[0];
    return { Reservations: [{ Instances: [{ State: { Name: s } }] }] }; } };
  return { ec2, calls, commands: { DescribeInstancesCommand, StartInstancesCommand } };
}

test('host token starts a stopped server; viewer token never does', async () => {
  const f = fakeEc2(['stopped']);
  const h = makeHandler({ control: ec2Control({ ...f, instanceId: 'i-1' }) });
  const auth = { authorization: 'Bearer bubble-secret' };
  const v = await h(ev('POST', '/api/token', { room: 'evt-1', user_id: 'u', role: 'viewer' }, auth));
  assert.equal(v.statusCode, 200);
  assert.equal(JSON.parse(v.body).server, undefined);
  assert.deepEqual(f.calls, []);
  const r = await h(ev('POST', '/api/token', { room: 'evt-1', user_id: 'u', role: 'host' }, auth));
  assert.equal(JSON.parse(r.body).server, 'starting');
  assert.deepEqual(f.calls, ['describe', 'start']);
});

test('wake waits for a server that is still stopping, then starts it', async () => {
  const f = fakeEc2(['stopping', 'stopping', 'stopped']);
  const c = ec2Control({ ...f, instanceId: 'i-1', sleep: async () => {} });
  assert.equal(await c.wake(), 'starting');
  assert.deepEqual(f.calls, ['describe', 'describe', 'describe', 'start']);
});

test('running server is left alone', async () => {
  const f = fakeEc2(['running']);
  assert.equal(await ec2Control({ ...f, instanceId: 'i-1' }).wake(), 'running');
  assert.deepEqual(f.calls, ['describe']);
});

test('unauthorised token request does not wake the server', async () => {
  const f = fakeEc2(['stopped']);
  const h = makeHandler({ control: ec2Control({ ...f, instanceId: 'i-1' }) });
  const r = await h(ev('POST', '/api/token', { room: 'evt-1', user_id: 'u', role: 'host' }, { authorization: 'Bearer wrong' }));
  assert.equal(r.statusCode, 401);
  assert.deepEqual(f.calls, []);
});

test('status and static files', async () => {
  const f = fakeEc2(['stopped']);
  const h = makeHandler({ control: ec2Control({ ...f, instanceId: 'i-1' }) });
  const s = await h(ev('GET', '/api/status'));
  assert.deepEqual(JSON.parse(s.body), { server: 'stopped' });
  const js = await h(ev('GET', '/sdk/dispohype-live.js'));
  assert.equal(js.statusCode, 200);
  assert.match(js.headers['content-type'], /javascript/);
  assert.equal((await h(ev('GET', '/../lambda.mjs'))).statusCode, 404);
});
