// DispoHype Live server: token API for Bubble + the player script, one Node process.
// Sits behind Caddy (TLS). LiveKit runs next to it. See ../deploy.
import http from 'node:http';
import { createReadStream, statSync } from 'node:fs';
import { extname, join, normalize, sep, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import api from './src/index.js';

const here = dirname(fileURLToPath(import.meta.url));
const PUBLIC = process.env.PUBLIC_DIR || join(here, '..', 'public');
const HOST = process.env.HOST || '127.0.0.1';
const PORT = Number(process.env.PORT || 8787);
const TRUST_PROXY = process.env.TRUST_PROXY === '1';
const env = process.env;

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.map': 'application/json' };

function clientIp(req) {
  if (TRUST_PROXY && req.headers['x-forwarded-for']) return String(req.headers['x-forwarded-for']).split(',')[0].trim();
  return req.socket.remoteAddress || '';
}

// Small fixed-window limiter for the public demo endpoint (Bubble's /api/token is secret-protected).
const hits = new Map();
function limited(ip, max = 20, windowMs = 60_000) {
  const now = Date.now();
  const h = hits.get(ip);
  if (!h || now - h.start > windowMs) { hits.set(ip, { start: now, n: 1 }); return false; }
  return ++h.n > max;
}
setInterval(() => { const now = Date.now(); for (const [k, v] of hits) if (now - v.start > 60_000) hits.delete(k); }, 60_000).unref();

// Static files for the SDK, vendor lib and demo pages.
const ASSETS = {
  async fetch(request) {
    const url = new URL(request.url);
    let p = decodeURIComponent(url.pathname);
    if (p.endsWith('/')) p += 'index.html';
    const file = normalize(join(PUBLIC, p));
    if (!file.startsWith(PUBLIC + sep)) return new Response('not found', { status: 404 });
    let st; try { st = statSync(file); } catch { return new Response('not found', { status: 404 }); }
    if (!st.isFile()) return new Response('not found', { status: 404 });
    const ext = extname(file);
    const cache = p.startsWith('/vendor/') ? 'public, max-age=86400' : ext === '.html' ? 'no-cache' : 'public, max-age=300';
    return new Response(createReadStream(file), {
      headers: { 'Content-Type': TYPES[ext] || 'application/octet-stream', 'Content-Length': String(st.size), 'Cache-Control': cache,
        'Access-Control-Allow-Origin': '*', 'X-Content-Type-Options': 'nosniff' },
    });
  },
};

async function toRequest(req) {
  const chunks = []; let size = 0;
  for await (const c of req) { size += c.length; if (size > 8192) throw Object.assign(new Error('too large'), { status: 413 }); chunks.push(c); }
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) if (typeof v === 'string') headers.set(k, v);
  const proto = TRUST_PROXY && req.headers['x-forwarded-proto'] ? req.headers['x-forwarded-proto'] : 'http';
  return new Request(`${proto}://${req.headers.host || 'localhost'}${req.url}`, {
    method: req.method, headers, body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks),
  });
}

const server = http.createServer(async (req, res) => {
  try {
    if (req.url.startsWith('/api/demo-token') && req.method === 'POST' && limited(clientIp(req))) {
      res.writeHead(429, { 'Content-Type': 'application/json' }); return res.end('{"error":"too many requests"}');
    }
    const response = await api.fetch(await toRequest(req), { ...env, ASSETS });
    res.writeHead(response.status, Object.fromEntries(response.headers));
    if (!response.body || req.method === 'HEAD') return res.end();
    for await (const chunk of response.body) res.write(chunk);
    res.end();
  } catch (e) {
    if (!res.headersSent) res.writeHead(e.status || 500, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ error: e.status ? e.message : 'internal error' }));
    if (!e.status) console.error(e);
  }
});

for (const k of ['LIVEKIT_URL', 'LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET', 'BUBBLE_SHARED_SECRET']) {
  if (!env[k]) console.warn(`warning: ${k} is not set`);
}
server.listen(PORT, HOST, () => console.log(`dispohype-live listening on http://${HOST}:${PORT}`));
