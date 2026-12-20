// POST /api/bots/:slug/tts  {text, said?}  → audio/mpeg in the host's Cartesia voice.
// Only voices the course's own script lines, or text inside an answer Claude just gave here
// (signed by the ask function), so nobody can make the host's voice say anything else.
// Every line is cached: a script line is paid for once, then free for every visitor.
import type { Config, Context } from "@netlify/functions";
import { createHash } from "node:crypto";
import { getStore } from "@netlify/blobs";
import BOTS from "./bots.generated.json" with { type: "json" };
import { okSaid } from "../lib/voice.mts";

const CARTESIA_URL = process.env.CARTESIA_URL || "https://api.cartesia.ai/tts/bytes";   // override only for local tests
const CARTESIA_VERSION = "2026-03-01";               // pinned, as in botbuilder/voice.py
const CARTESIA_MODEL = "sonic-3";
const PER_CHAR = 49 / 1_250_000;                     // Cartesia Startup plan, about 1 credit a character
const MONTHLY_USD = Number(process.env.GLOBAL_MONTHLY_USD || "200");   // shared with Claude's answers
const norm = (t: string) => t.replace(/\s+/g, " ").trim();
const split = (t: string) => t.split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean);
const sets = new Map<string, Set<string>>();

export default async (req: Request, context: Context) => {
  const slug = context.params?.slug ?? new URL(req.url).pathname.split("/")[3];
  const b: any = (BOTS as any)[slug];
  if (!b) return new Response("Not found", { status: 404 });
  const apiKey = process.env.CARTESIA_API_KEY, voice = process.env.CARTESIA_VOICE_ID || b.voice;
  if (!apiKey || !voice) return new Response("Voice is not set up.", { status: 501 });
  let body: any;
  try { body = await req.json(); } catch { return new Response("Bad JSON", { status: 400 }); }
  const text = norm(String(body?.text || "")).slice(0, 600);
  if (!text) return new Response("No text", { status: 400 });

  if (!sets.has(slug)) sets.set(slug, new Set(b.lines));
  const lines = sets.get(slug)!, said = okSaid(slug, body?.said);
  const allowed = split(text).every(s => lines.has(s)) || (!!said && norm(said).includes(text));
  if (!allowed) return new Response("Not a line this bot says.", { status: 403 });

  const cache = getStore("voice"), k = `${voice}/${createHash("sha1").update(text).digest("hex")}`;
  const hit = await cache.get(k, { type: "arrayBuffer" });
  if (hit) return audio(hit);

  const spend = getStore("spend"), month = new Date().toISOString().slice(0, 7);
  const [c, v] = await Promise.all([spend.get(`claude-${month}`), spend.get(`voice-${month}`)]);
  if (Number(c || 0) + Number(v || 0) >= MONTHLY_USD) return new Response("Monthly limit reached.", { status: 503 });

  const r = await fetch(CARTESIA_URL, {
    method: "POST",
    headers: { "X-API-Key": apiKey, "Cartesia-Version": CARTESIA_VERSION, "Content-Type": "application/json" },
    body: JSON.stringify({ model_id: CARTESIA_MODEL, transcript: text, language: "en", voice: { mode: "id", id: voice },
      output_format: { container: "mp3", sample_rate: 44100, bit_rate: 128000 } }),
  }).catch(() => null);
  if (!r || !r.ok) { console.error("cartesia failed", r?.status, r && (await r.text()).slice(0, 300)); return new Response("The voice service failed.", { status: 502 }); }
  const buf = await r.arrayBuffer();
  await Promise.all([
    cache.set(k, buf).catch(() => {}),
    spend.set(`voice-${month}`, String(Number(v || 0) + text.length * PER_CHAR)).catch(() => {}),   // not atomic: close enough for a cap
  ]);
  return audio(buf);
};
const audio = (buf: ArrayBuffer) => new Response(buf, { headers: { "Content-Type": "audio/mpeg", "Cache-Control": "no-store" } });

export const config: Config = {
  path: "/api/bots/:slug/tts", method: "POST",
  rateLimit: { windowLimit: 150, windowSize: 60, aggregateBy: ["ip", "domain"] },
};
