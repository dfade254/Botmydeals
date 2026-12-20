// The owner's session viewer (site/admin/): needs "Authorization: Bearer <LEADS_KEY>".
//   GET /api/bots/:slug/sessions          the latest 200 sessions, newest first
//   GET /api/bots/:slug/sessions/:sid     one session: its questions and answers, in order
import type { Config, Context } from "@netlify/functions";
import BOTS from "./bots.generated.json" with { type: "json" };
import { isOwner, store, sidTime } from "../lib/sessions.mts";

export default async (req: Request, context: Context) => {
  const parts = new URL(req.url).pathname.split("/");
  const slug = context.params?.slug ?? parts[3], sid = context.params?.sid ?? parts[5];
  if (!(slug in BOTS)) return new Response("Not found", { status: 404 });
  if (!isOwner(req)) return new Response("Forbidden", { status: 403 });
  const s = store();
  if (sid) {
    if (!/^[0-9a-z]{9}-[0-9a-z]{4,10}$/.test(sid)) return new Response("Not found", { status: 404 });
    const { blobs } = await s.list({ prefix: `${slug}/${sid}/t/` });
    const turns = (await Promise.all(blobs.map(b => s.get(b.key, { type: "json" })))).filter(Boolean).sort((x: any, y: any) => x.at - y.at);
    const [meta, lead, paid] = await Promise.all(["meta", "lead", "paid"].map(k => s.get(`${slug}/${sid}/${k}`, { type: "json" })));
    return Response.json({ sid, meta, lead, paid, turns }, { headers: { "Cache-Control": "no-store" } });
  }
  const { directories } = await s.list({ prefix: `${slug}/`, directories: true });
  const sids = directories.map(d => d.slice(slug.length + 1).replace(/\/$/, "")).sort().reverse().slice(0, 200);
  const rows = await Promise.all(sids.map(async id => {
    const [meta, lead, paid] = await Promise.all(["meta", "lead", "paid"].map(k => s.get(`${slug}/${id}/${k}`, { type: "json" }))) as any[];
    return { sid: id, started: sidTime(id), ...(meta || {}), email: lead?.email || paid?.email || "", paid: paid ? { amount: paid.amount, currency: paid.currency } : null };
  }));
  return Response.json({ lessons: (BOTS as any)[slug].steps, sessions: rows }, { headers: { "Cache-Control": "no-store" } });
};

export const config: Config = {
  path: ["/api/bots/:slug/sessions", "/api/bots/:slug/sessions/:sid"], method: "GET",
  rateLimit: { windowLimit: 60, windowSize: 60, aggregateBy: ["ip", "domain"] },
};
