// POST /api/bots/:slug/event: visitor analytics beacons. Counted per day in Netlify Blobs.
import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import BOTS from "./bots.generated.json" with { type: "json" };
import { okSid, touch } from "../lib/sessions.mts";

const EVENTS = new Set(["start", "slide", "question", "scripted", "ai", "offer", "click", "lead", "complete"]);

export default async (req: Request, context: Context) => {
  const slug = (context.params?.slug ?? new URL(req.url).pathname.split("/")[3]);
  try {
    const d = JSON.parse((await req.text()).slice(0, 2000));
    if (slug in BOTS && EVENTS.has(d?.ev)) {
      const s = getStore("stats"), key = `${slug}/${new Date().toISOString().slice(0, 10)}`;
      const day: Record<string, number> = (await s.get(key, { type: "json" })) || {};
      day[d.ev] = (day[d.ev] || 0) + 1;                  // not atomic: rough counts are fine here
      await s.setJSON(key, day);
      // The session's own progress, for the owner's session list.
      if (okSid(d.sid) && ["start", "slide", "offer", "click", "complete"].includes(d.ev)) await touch(slug, d.sid, m => {
        if (d.ev === "slide" && Number.isInteger(d.v) && d.v < 200) m.maxLesson = Math.max(m.maxLesson, d.v);
        if (d.ev === "offer") m.offer = true;
        if (d.ev === "click") m.clicks++;
        if (d.ev === "complete") m.completed = true;
      });
    }
  } catch {}
  return new Response(null, { status: 204 });
};

export const config: Config = {
  path: "/api/bots/:slug/event", method: "POST",
  rateLimit: { windowLimit: 60, windowSize: 60, aggregateBy: ["ip", "domain"] },
};
