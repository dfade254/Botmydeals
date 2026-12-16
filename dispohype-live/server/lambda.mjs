// AWS Lambda entry point (Function URL). Always available, costs ~$0 at DispoHype's volume
// (Lambda free tier: 1M requests/month). It serves:
//   /sdk/dispohype-live.js, /vendor/livekit-client.umd.js, /host.html, /watch.html  (static)
//   POST /api/token        Bubble backend → signed token; host tokens start the video server
//   POST /api/demo-token   test pages (only while DEMO_PASSCODE is set)
//   GET  /api/status       video server state
// The EC2 video server stops itself when nobody is live (deploy/idle-shutdown.py).
//
// Environment: LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, BUBBLE_SHARED_SECRET,
//   DEMO_PASSCODE (optional), ALLOWED_ORIGINS (optional), INSTANCE_ID (the EC2 video server)

import { readFile } from 'node:fs/promises';
import { dirname, extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import api from './src/index.js';

const PUBLIC = join(dirname(fileURLToPath(import.meta.url)), 'public');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml' };
const fileCache = new Map();

const ASSETS = {
  async fetch(request) {
    let p = decodeURIComponent(new URL(request.url).pathname);
    if (p.endsWith('/')) p += 'index.html';
    const file = normalize(join(PUBLIC, p));
    if (!file.startsWith(PUBLIC + sep)) return new Response('not found', { status: 404 });
    let body = fileCache.get(file);
    if (!body) {
      try { body = await readFile(file); } catch { return new Response('not found', { status: 404 }); }
      fileCache.set(file, body);
    }
    const ext = extname(file);
    const cache = p.startsWith('/vendor/') ? 'public, max-age=86400' : ext === '.html' ? 'no-cache' : 'public, max-age=300';
    return new Response(body, { headers: { 'Content-Type': TYPES[ext] || 'application/octet-stream', 'Cache-Control': cache,
      'Access-Control-Allow-Origin': '*', 'X-Content-Type-Options': 'nosniff' } });
  },
};

/** EC2 control for the video server. `ec2` is an object with send(command); injectable for tests. */
export function ec2Control({ ec2, commands, instanceId, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) }) {
  const { DescribeInstancesCommand, StartInstancesCommand } = commands;
  async function state() {
    const out = await ec2.send(new DescribeInstancesCommand({ InstanceIds: [instanceId] }));
    return out.Reservations?.[0]?.Instances?.[0]?.State?.Name || 'unknown';
  }
  async function wake() {
    let s = await state();
    // Just shut itself down? Wait for "stopped" (usually < 30 s), then start again.
    for (let i = 0; i < 10 && s === 'stopping'; i++) { await sleep(2000); s = await state(); }
    if (s === 'stopped') { await ec2.send(new StartInstancesCommand({ InstanceIds: [instanceId] })); return 'starting'; }
    if (s === 'pending') return 'starting';
    return s; // running | stopping | unknown
  }
  return { state, wake };
}

async function toRequest(event) {
  const h = event.headers || {};
  const qs = event.rawQueryString ? '?' + event.rawQueryString : '';
  const method = event.requestContext?.http?.method || 'GET';
  const body = event.body == null ? undefined : event.isBase64Encoded ? Buffer.from(event.body, 'base64') : event.body;
  return new Request(`https://${h.host || 'lambda.local'}${event.rawPath || '/'}${qs}`, {
    method, headers: h, body: ['GET', 'HEAD'].includes(method) ? undefined : body,
  });
}

async function toResult(response) {
  const headers = Object.fromEntries(response.headers);
  const ct = headers['content-type'] || '';
  const buf = Buffer.from(await response.arrayBuffer());
  const binary = ct.startsWith('image/');
  return { statusCode: response.status, headers, body: binary ? buf.toString('base64') : buf.toString('utf8'), isBase64Encoded: binary };
}

export function makeHandler({ control } = {}) {
  return async (event) => {
    const env = { ...process.env, ASSETS };
    if (control) { env.WAKE = control.wake; env.SERVER_STATUS = control.state; }
    return toResult(await api.fetch(await toRequest(event), env));
  };
}

let realHandler;
export const handler = async (event) => {
  if (!realHandler) {
    let control;
    if (process.env.INSTANCE_ID) {
      // AWS SDK v3 ships with the Lambda Node.js runtime; nothing to bundle.
      const sdk = await import('@aws-sdk/client-ec2');
      control = ec2Control({ ec2: new sdk.EC2Client({}), commands: sdk, instanceId: process.env.INSTANCE_ID });
    }
    realHandler = makeHandler({ control });
  }
  return realHandler(event);
};
