// Mints LiveKit access tokens (HS256 JWTs) with Web Crypto only.
// No npm dependency, so it runs unchanged on Cloudflare Workers, Node 18+ and Deno.
// Token format: https://docs.livekit.io/home/get-started/authentication/

const enc = new TextEncoder();

function b64url(bytes) {
  let bin = '';
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

const b64urlJson = (obj) => b64url(enc.encode(JSON.stringify(obj)));

async function hmacSha256(secret, data) {
  const key = await crypto.subtle.importKey(
    'raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(data)));
}

/**
 * Permissions for each DispoHype role. The browser never chooses these:
 * the role comes from Bubble's backend (or the demo passcode check).
 *  - host:    publishes camera + mic, sends data (chat/pins later).
 *  - cohost:  same as host (Phase 5 invites a co-host).
 *  - viewer:  subscribe only (+ data, used for chat/reactions in Phase 2).
 *             Phase 1 keeps viewers visible because LiveKit's room.numParticipants
 *             does not count hidden participants (verified against livekit-server 1.14).
 *             Phase 2 moves the viewer count to the room's Durable Object and then sets
 *             hidden: true, so 10,000 viewers do not each receive every join/leave.
 */
export const ROLE_GRANTS = {
  host:   { canPublish: true,  canSubscribe: true, canPublishData: true, hidden: false },
  cohost: { canPublish: true,  canSubscribe: true, canPublishData: true, hidden: false },
  viewer: { canPublish: false, canSubscribe: true, canPublishData: true, hidden: false },
};

/**
 * @param {object} o
 * @param {string} o.apiKey      LiveKit API key   (server secret store only)
 * @param {string} o.apiSecret   LiveKit API secret (server secret store only)
 * @param {string} o.identity    Unique, stable user id (Bubble unique id)
 * @param {string} o.name        Display name
 * @param {string} o.room        Room name
 * @param {'host'|'cohost'|'viewer'} o.role
 * @param {object} [o.metadata]  Public profile data visible to other participants
 * @param {number} [o.ttlSeconds=600] How long the token may be used to JOIN.
 *        LiveKit refreshes the token inside an open connection, so a short
 *        TTL does not end long broadcasts.
 */
export async function createAccessToken(o) {
  const grants = ROLE_GRANTS[o.role];
  if (!grants) throw new Error(`unknown role: ${o.role}`);
  const now = Math.floor(Date.now() / 1000);
  const ttl = o.ttlSeconds ?? 600;
  const payload = {
    iss: o.apiKey,
    sub: o.identity,
    name: o.name,
    nbf: now - 10,            // tolerate small clock skew
    exp: now + ttl,
    jti: o.identity + ':' + crypto.randomUUID(),
    metadata: JSON.stringify({ ...(o.metadata || {}), role: o.role }),
    attributes: { role: o.role },
    video: {
      room: o.room,
      roomJoin: true,
      canUpdateOwnMetadata: false, // stops a user renaming themselves (impersonation)
      ...grants,
    },
  };
  const unsigned = b64urlJson({ alg: 'HS256', typ: 'JWT' }) + '.' + b64urlJson(payload);
  const sig = b64url(await hmacSha256(o.apiSecret, unsigned));
  return { token: unsigned + '.' + sig, expiresAt: (now + ttl) * 1000 };
}
