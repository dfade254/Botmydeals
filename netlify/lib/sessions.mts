// Saved sessions, in the Netlify Blobs store "sessions":
//   <slug>/<sid>/meta            {started, last, maxLesson, questions, offer, clicks, completed}
//   <slug>/<sid>/t/<time>-<rand> {at, lesson, q, a, by}       one question and its answer
//   <slug>/<sid>/lead            {email, at}
//   <slug>/<sid>/paid            {at, amount, currency, email}   from the Stripe webhook
// A session id starts with its start time in base 36, so keys sort by date.
import { getStore } from "@netlify/blobs";

export const KEEP_DAYS = 90;
const SID = /^[0-9a-z]{9}-[0-9a-z]{4,10}$/;
export const store = () => getStore("sessions");
export const sidTime = (sid: string) => parseInt(sid.slice(0, 9), 36);

// A real, recent session id: refuses made-up or old ids, so nobody can write into the past.
export function okSid(sid: unknown): sid is string {
  if (typeof sid !== "string" || !SID.test(sid)) return false;
  const age = Date.now() - sidTime(sid);
  return age > -5 * 60e3 && age < 24 * 3600e3;
}

export async function touch(slug: string, sid: string, change: (m: any) => void) {
  const s = store(), key = `${slug}/${sid}/meta`;
  const m: any = (await s.get(key, { type: "json" })) || { started: sidTime(sid), maxLesson: -1, questions: 0, offer: false, clicks: 0, completed: false };
  change(m); m.last = Date.now();
  await s.setJSON(key, m);                                  // not atomic: a lost count now and then is fine
}

// The owner's key (LEADS_KEY), sent as "Authorization: Bearer …".
export function isOwner(req: Request) {
  const k = process.env.LEADS_KEY;
  return !!k && k.length >= 12 && req.headers.get("authorization") === `Bearer ${k}`;
}
