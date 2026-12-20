// Shared by ask (signs what Claude said) and tts (voices only signed answers and script lines).
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

// A server-only key: VOICE_SIGNING_SECRET if set, else derived from the Anthropic key.
function key() {
  const k = process.env.VOICE_SIGNING_SECRET || process.env.ANTHROPIC_API_KEY || "";
  return k ? createHash("sha256").update("bb-voice:" + k).digest() : null;
}
export function signSaid(slug: string, ts: number, text: string): string {
  const k = key(); return k ? createHmac("sha256", k).update(`${slug}\n${ts}\n${text}`).digest("hex") : "";
}
export function okSaid(slug: string, said: any, maxAgeMs = 15 * 60e3): string | null {
  if (!said || typeof said.text !== "string" || typeof said.sig !== "string" || !Number.isFinite(said.ts)) return null;
  if (Date.now() - said.ts > maxAgeMs || said.ts - Date.now() > 60e3) return null;
  const want = Buffer.from(signSaid(slug, said.ts, said.text), "hex"), got = Buffer.from(said.sig, "hex");
  return want.length && got.length === want.length && timingSafeEqual(got, want) ? said.text : null;
}
