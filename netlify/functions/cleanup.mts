// Runs daily: deletes saved sessions older than 90 days (KEEP_DAYS). Emails (store "leads") are kept.
import type { Config } from "@netlify/functions";
import { KEEP_DAYS, sidTime, store } from "../lib/sessions.mts";

export default async () => {
  const s = store(), cutoff = Date.now() - KEEP_DAYS * 864e5;
  let gone = 0;
  for await (const page of s.list({ paginate: true })) {
    for (const b of page.blobs) {
      const sid = b.key.split("/")[1] || "";
      if (sidTime(sid) < cutoff) { await s.delete(b.key); gone++; }
    }
  }
  console.log(`cleanup: deleted ${gone} saved items older than ${KEEP_DAYS} days`);
};

export const config: Config = { schedule: "@daily" };
