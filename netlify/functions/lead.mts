// POST /api/bots/:slug/lead: a visitor's email ("Email me the details"), kept in Netlify Blobs.
// GET  /api/bots/:slug/leads.csv with "Authorization: Bearer <LEADS_KEY>": download them.
import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import BOTS from "./bots.generated.json" with { type: "json" };
import { isOwner, okSid, store } from "../lib/sessions.mts";

const EMAIL = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/;
const csv = (s: string) => `"${String(s).replace(/"/g, '""')}"`;

export default async (req: Request, context: Context) => {
  const slug = (context.params?.slug ?? new URL(req.url).pathname.split("/")[3]);
  if (!(slug in BOTS)) return new Response("Not found", { status: 404 });
  const leads = getStore("leads");
  if (req.method === "GET") {
    if (!isOwner(req)) return new Response("Forbidden", { status: 403 });
    const { blobs } = await leads.list({ prefix: `${slug}/` });
    const rows = await Promise.all(blobs.map(x => leads.get(x.key, { type: "json" })));
    const body = "email,note,at\n" + rows.filter(Boolean).map((r: any) => [r.email, r.note, new Date(r.at).toISOString()].map(csv).join(",")).join("\n");
    return new Response(body, { headers: { "Content-Type": "text/csv", "Content-Disposition": `attachment; filename="leads-${slug}.csv"` } });
  }
  let d: any;
  try { d = JSON.parse((await req.text()).slice(0, 2000)); } catch { return new Response("Bad request", { status: 400 }); }
  const email = String(d?.email || "").trim().slice(0, 200);
  if (!EMAIL.test(email)) return new Response("That email looks invalid.", { status: 400 });
  const at = Date.now();
  await leads.setJSON(`${slug}/${at}-${Math.random().toString(36).slice(2, 8)}`, { email, note: String(d.note || "").slice(0, 300), at });
  if (okSid(d.sid)) await store().setJSON(`${slug}/${d.sid}/lead`, { email, at });   // shown with the session
  return Response.json({ ok: true });
};

export const config: Config = {
  path: ["/api/bots/:slug/lead", "/api/bots/:slug/leads.csv"],
  rateLimit: { windowLimit: 10, windowSize: 60, aggregateBy: ["ip", "domain"] },
};
