// DispoHype Live — HTTP API (runs inside server.js on your own server).
//
// Routes
//   GET  /api/health       liveness check (no secrets)
//   POST /api/token        Bubble backend → here. Bearer BUBBLE_SHARED_SECRET.
//                          Bubble decides who the user is and which role they get.
//   POST /api/demo-token   Two-device test without Bubble. Only enabled while
//                          DEMO_PASSCODE is set. Remove it in production.
//   GET  /api/status       Video server state (stopped / pending / running …), if
//                          the platform provides env.SERVER_STATUS (AWS Lambda does).
//
// Host tokens also call env.WAKE() when the platform provides it (AWS Lambda
// starts the stopped EC2 video server). Viewer tokens never start the server.
//   everything else        static files from /public (SDK, demo pages, vendor libs)
//
// Environment (.env): LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET,
//   BUBBLE_SHARED_SECRET, DEMO_PASSCODE (optional), ALLOWED_ORIGINS (optional)
// Written against the standard Request/Response API, so it also runs on
// Deno, Bun or Cloudflare Workers if you ever want that.

import { createAccessToken } from './livekit-token.js';

const ROOM_RE = /^[A-Za-z0-9_-]{1,64}$/;
const ID_RE = /^[A-Za-z0-9_.:-]{1,80}$/;
const ROLES = new Set(['host', 'cohost', 'viewer']);

export class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

export function cleanName(v) {
  if (typeof v !== 'string') return '';
  // Strip control chars, angle brackets and zero-width/bidi characters used for impersonation tricks.
  return v.replace(/[\u0000-\u001f\u007f<>​-‏‪-‮⁦-⁩]/g, '')
    .replace(/\s+/g, ' ').trim().slice(0, 40);
}

export function cleanUrl(v) {
  if (typeof v !== 'string' || !v) return '';
  try {
    const u = new URL(v.startsWith('//') ? 'https:' + v : v); // Bubble image URLs start with //
    return u.protocol === 'https:' ? u.toString().slice(0, 500) : '';
  } catch { return ''; }
}

const enc = new TextEncoder();
// Constant-time comparison: hash both sides, then compare the fixed-length digests.
async function safeEqual(a, b) {
  const [x, y] = await Promise.all([a, b].map(async (s) =>
    new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(String(s))))));
  let diff = a.length === b.length ? 0 : 1;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

function corsHeaders(req, env) {
  const origin = req.headers.get('Origin');
  const allowed = (env.ALLOWED_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
  if (!origin || !allowed.includes(origin)) return {};
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Methods': 'POST, GET, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '600',
    Vary: 'Origin',
  };
}

function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...extra },
  });
}

async function readJson(req) {
  if (!(req.headers.get('Content-Type') || '').includes('application/json')) {
    throw new HttpError(415, 'Content-Type must be application/json');
  }
  const text = await req.text();
  if (text.length > 4096) throw new HttpError(413, 'body too large');
  try { return JSON.parse(text); } catch { throw new HttpError(400, 'invalid JSON'); }
}

function requireConfig(env) {
  for (const k of ['LIVEKIT_URL', 'LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET']) {
    if (!env[k]) throw new HttpError(500, `server not configured: ${k} missing`);
  }
}

async function wake(env, role) {
  if (role === 'viewer' || typeof env.WAKE !== 'function') return undefined;
  try { return await env.WAKE(); } catch (e) { console.error('wake failed', e); return 'unknown'; }
}

async function issue(env, { room, identity, name, role, avatar, ttlSeconds }) {
  const server = await wake(env, role);
  const { token, expiresAt } = await createAccessToken({
    apiKey: env.LIVEKIT_API_KEY,
    apiSecret: env.LIVEKIT_API_SECRET,
    identity, name, room, role,
    metadata: { avatar },
    ttlSeconds,
  });
  const out = { url: env.LIVEKIT_URL, token, room, identity, role, expires_at: expiresAt };
  if (server) out.server = server;
  return out;
}

// Bubble backend workflow → here. Bubble has already checked the user
// (Current User inside a backend workflow cannot be forged by the browser).
async function bubbleToken(req, env) {
  if (!env.BUBBLE_SHARED_SECRET) throw new HttpError(500, 'server not configured: BUBBLE_SHARED_SECRET missing');
  const auth = req.headers.get('Authorization') || '';
  const presented = auth.startsWith('Bearer ') ? auth.slice(7) : '';
  if (!presented || !(await safeEqual(presented, env.BUBBLE_SHARED_SECRET))) {
    throw new HttpError(401, 'unauthorized');
  }
  requireConfig(env);
  const b = await readJson(req);
  const room = String(b.room || '');
  const identity = String(b.user_id || '');
  const role = String(b.role || 'viewer').toLowerCase();
  if (!ROOM_RE.test(room)) throw new HttpError(400, 'room must be 1-64 chars: letters, digits, _ or -');
  if (!ID_RE.test(identity)) throw new HttpError(400, 'user_id is invalid');
  if (!ROLES.has(role)) throw new HttpError(400, 'role must be host, cohost or viewer');
  const name = cleanName(b.name) || 'Guest';
  return json(await issue(env, { room, identity, name, role, avatar: cleanUrl(b.avatar_url), ttlSeconds: 600 }));
}

// Two-device test without Bubble.
async function demoToken(req, env) {
  if (!env.DEMO_PASSCODE) throw new HttpError(404, 'demo mode is off');
  requireConfig(env);
  const b = await readJson(req);
  if (!(await safeEqual(String(b.passcode || ''), env.DEMO_PASSCODE))) {
    throw new HttpError(401, 'wrong passcode');
  }
  const room = String(b.room || '');
  const role = String(b.role || 'viewer');
  if (!ROOM_RE.test(room)) throw new HttpError(400, 'room must be 1-64 chars: letters, digits, _ or -');
  if (role !== 'host' && role !== 'viewer') throw new HttpError(400, 'role must be host or viewer');
  const name = cleanName(b.name) || (role === 'host' ? 'Host' : 'Viewer');
  const identity = `demo-${role}-${crypto.randomUUID().slice(0, 8)}`;
  return json(await issue(env, { room, identity, name, role, avatar: '', ttlSeconds: 600 }), 200, corsHeaders(req, env));
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === 'OPTIONS' && url.pathname.startsWith('/api/')) {
      return new Response(null, { status: 204, headers: corsHeaders(req, env) });
    }
    try {
      if (url.pathname === '/api/health') return json({ ok: true, livekit: !!env.LIVEKIT_URL });
      if (url.pathname === '/api/status' && typeof env.SERVER_STATUS === 'function') {
        return json({ server: await env.SERVER_STATUS() }, 200, { 'Access-Control-Allow-Origin': '*' });
      }
      if (url.pathname === '/api/token' && req.method === 'POST') return await bubbleToken(req, env);
      if (url.pathname === '/api/demo-token' && req.method === 'POST') return await demoToken(req, env);
      if (url.pathname.startsWith('/api/')) throw new HttpError(404, 'not found');
      if (env.ASSETS) return env.ASSETS.fetch(req);
      return new Response('not found', { status: 404 });
    } catch (e) {
      const status = e instanceof HttpError ? e.status : 500;
      if (status === 500) console.error(e);
      return json({ error: e instanceof HttpError ? e.message : 'internal error' }, status, corsHeaders(req, env));
    }
  },
};
