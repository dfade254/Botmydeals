// Stripe webhook: POST /api/stripe/webhook
// In Stripe: Developers → Webhooks → Add endpoint → https://YOUR-SITE/api/stripe/webhook,
// event "checkout.session.completed". Put its signing secret (whsec_…) in STRIPE_WEBHOOK_SECRET.
// A paid checkout is saved in the "sales" store (kept), and on the visitor's session (shown in /admin/).
import type { Config } from "@netlify/functions";
import { createHmac, timingSafeEqual } from "node:crypto";
import { getStore } from "@netlify/blobs";
import BOTS from "./bots.generated.json" with { type: "json" };
import { store } from "../lib/sessions.mts";

const SID = /^[0-9a-z]{9}-[0-9a-z]{4,10}$/;

// Stripe-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "t.body">; refuse anything older than 5 minutes.
export function verify(body: string, header: string | null, secret: string, now = Date.now()) {
  if (!header) return false;
  const parts = header.split(",").map(p => p.split("="));
  const t = parts.find(([k]) => k === "t")?.[1];
  const sigs = parts.filter(([k]) => k === "v1").map(([, v]) => v);
  if (!t || !sigs.length || Math.abs(now / 1000 - Number(t)) > 300) return false;
  const want = createHmac("sha256", secret).update(`${t}.${body}`).digest();
  return sigs.some(s => { const got = Buffer.from(s, "hex"); return got.length === want.length && timingSafeEqual(got, want); });
}

export default async (req: Request) => {
  const secret = process.env.STRIPE_WEBHOOK_SECRET;
  if (!secret) return new Response("Not configured", { status: 503 });
  const body = await req.text();
  if (!verify(body, req.headers.get("stripe-signature"), secret)) return new Response("Bad signature", { status: 400 });
  let ev: any;
  try { ev = JSON.parse(body); } catch { return new Response("Bad JSON", { status: 400 }); }
  if (ev.type !== "checkout.session.completed") return new Response(null, { status: 204 });

  const cs = ev.data?.object || {};
  const [slug, sid] = String(cs.client_reference_id || "").split("__");
  const known = slug in BOTS;
  const sale = {
    at: (ev.created || 0) * 1000 || Date.now(), checkout: String(cs.id || ""), status: String(cs.payment_status || ""),
    amount: Number(cs.amount_total) || 0, currency: String(cs.currency || ""),
    email: String(cs.customer_details?.email || cs.customer_email || "").slice(0, 200),
    bot: known ? slug : "", sid: known && SID.test(sid || "") ? sid : "",
  };
  // Keyed by the checkout id: Stripe can send the same event twice, and the second simply overwrites the first.
  await getStore("sales").setJSON(`${sale.bot || "other"}/${sale.checkout || ev.id}`, sale);
  if (sale.sid) await store().setJSON(`${slug}/${sale.sid}/paid`, { at: sale.at, amount: sale.amount, currency: sale.currency, email: sale.email });
  return new Response(null, { status: 204 });
};

export const config: Config = { path: "/api/stripe/webhook", method: "POST" };
