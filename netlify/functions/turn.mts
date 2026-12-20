// POST /api/bots/:slug/turn: one visitor question and the answer Maya gave, saved for the owner.
import type { Config, Context } from "@netlify/functions";
import BOTS from "./bots.generated.json" with { type: "json" };
import { okSid, store, touch } from "../lib/sessions.mts";

export default async (req: Request, context: Context) => {
  const slug = context.params?.slug ?? new URL(req.url).pathname.split("/")[3];
  if (!(slug in BOTS)) return new Response("Not found", { status: 404 });
  let d: any;
  try { d = JSON.parse((await req.text()).slice(0, 6000)); } catch { return new Response("Bad request", { status: 400 }); }
  const q = String(d?.q || "").trim().slice(0, 500), a = String(d?.a || "").trim().slice(0, 2000);
  if (!okSid(d?.sid) || !q || !a) return new Response("Bad request", { status: 400 });
  const at = Date.now(), lesson = Number.isInteger(d.lesson) && d.lesson >= 0 && d.lesson < 200 ? d.lesson : null;
  const by = ["script", "ai", "offline"].includes(d.by) ? d.by : "script";
  await store().setJSON(`${slug}/${d.sid}/t/${at.toString(36)}-${Math.random().toString(36).slice(2, 6)}`, { at, lesson, q, a, by });
  await touch(slug, d.sid, m => { m.questions++; });
  return new Response(null, { status: 204 });
};

export const config: Config = {
  path: "/api/bots/:slug/turn", method: "POST",
  rateLimit: { windowLimit: 30, windowSize: 60, aggregateBy: ["ip", "domain"] },
};
