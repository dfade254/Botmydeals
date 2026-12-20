// POST /api/bots/:slug/ask: a visitor's question → Claude, streamed back as server-sent events,
// the same events the Python server sends: {type:"text"} {type:"tool"} {type:"error"} {type:"done"}.
// The bot's instructions come from bots.generated.json (built from the saved course), never from the page.
import Anthropic from "@anthropic-ai/sdk";
import { getStore } from "@netlify/blobs";
import { signSaid } from "../lib/voice.mts";
import type { Config, Context } from "@netlify/functions";
import BOTS from "./bots.generated.json" with { type: "json" };

type Bot = { type: string; system: string; tools: any[]; steps: number };
const bots = BOTS as Record<string, Bot>;

const MODEL = process.env.BOTBUILDER_MODEL || "claude-opus-5-5";
const EFFORT = (process.env.BOTBUILDER_EFFORT || "low") as "low" | "medium" | "high";
const MONTHLY_USD = Number(process.env.GLOBAL_MONTHLY_USD || "200");   // Claude's answers plus the voice, per month
const MAX_TOOL_ROUNDS = 3;
const REFUSAL = "Sorry, I can't help with that one. Is there anything else about the course I can answer?";
// $ per token. Anything else is priced like Opus 5 so the cap errs on the safe side.
const PRICES: Record<string, { in: number; out: number; read: number; write: number }> = {
  "claude-opus-5-5": { in: 4e-6, out: 20e-6, read: 0.2e-6, write: 5e-6 },
  "claude-sonnet-5-5": { in: 2e-6, out: 10e-6, read: 0.1e-6, write: 2.5e-6 },
  "claude-haiku-5-5": { in: 0.1e-6, out: 0.5e-6, read: 0.01e-6, write: 0.125e-6 },
};
const OTHER = { in: 5e-6, out: 25e-6, read: 0.5e-6, write: 6.25e-6 };
const EMAIL = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/;

let client: Anthropic | null = null;
const month = () => new Date().toISOString().slice(0, 7);

function cost(usage: any, model: string): number {
  // With a fallback, usage.iterations lists every attempt; the top-level numbers cover only the last.
  const parts: [any, string][] = usage?.iterations?.length ? usage.iterations.map((u: any) => [u, u.model || model]) : [[usage, model]];
  return parts.reduce((t, [u, m]) => {
    const p = PRICES[m] || OTHER;
    return t + (u.input_tokens || 0) * p.in + (u.output_tokens || 0) * p.out
      + (u.cache_read_input_tokens || 0) * p.read + (u.cache_creation_input_tokens || 0) * p.write;
  }, 0);
}

function cleanMessages(raw: unknown) {
  if (!Array.isArray(raw) || !raw.length) throw new Error("messages must be a non-empty list");
  const out: { role: "user" | "assistant"; content: string }[] = [];
  for (const m of raw.slice(-12)) {
    if (!m || (m.role !== "user" && m.role !== "assistant")) throw new Error("bad message");
    const text = String(m.content ?? "").trim().slice(0, 700) || "…";
    if (out.length && out[out.length - 1].role === m.role) out[out.length - 1].content += "\n" + text;
    else out.push({ role: m.role, content: text });
  }
  while (out.length && out[0].role !== "user") out.shift();
  if (!out.length || out[out.length - 1].role !== "user") throw new Error("the last message must be the visitor's");
  return out;
}

// Eager input streaming means the API doesn't validate tool inputs: we do.
function invalid(tool: any, args: any): string | null {
  const s = tool.input_schema;
  if (!args || typeof args !== "object" || Array.isArray(args)) return "input must be an object";
  if (Object.keys(args).some(k => !(k in s.properties))) return "unexpected fields";
  for (const k of s.required) {
    const want = s.properties[k].type, v = args[k];
    if (want === "string" ? typeof v !== "string" : !Number.isInteger(v)) return `${k} must be a ${want}`;
  }
  return null;
}
function runTool(name: string, args: any, b: Bot): string {
  if (name === "show_checkout_link") return "The checkout button is on screen.";
  if (name === "save_lead") return EMAIL.test(String(args.email || "").trim()) ? "Saved." : "That email looks invalid; ask the visitor to repeat it.";
  if (name === "show_slide") return Number.isInteger(args.number) && args.number >= 1 && args.number <= b.steps ? `Number ${args.number} is on screen.` : `There is no slide ${args.number}.`;
  return "unknown tool";
}
// Split a reply at its last fallback block: before it only text is sent back next turn.
function afterFallback(content: any[]): [any[], any[]] {
  let cut = -1;
  content.forEach((b, i) => { if (b.type === "fallback") cut = i; });
  if (cut < 0) return [content, content];
  return [[...content.slice(0, cut).filter(b => b.type === "text"), ...content.slice(cut)], content.slice(cut + 1)];
}

export default async (req: Request, context: Context) => {
  const slug = context.params?.slug ?? new URL(req.url).pathname.split("/")[3], b = bots[slug];
  if (!b) return new Response("Not found", { status: 404 });
  if (!process.env.ANTHROPIC_API_KEY) return new Response("AI answers are off on this site.", { status: 503 });
  const spend = getStore("spend");
  const key = `claude-${month()}`;
  const voiceSpent = Number(await spend.get(`voice-${month()}`) || 0);              // the cap covers Claude and the voice
  if (Number(await spend.get(key) || 0) + voiceSpent >= MONTHLY_USD) return new Response("Monthly limit reached.", { status: 503 });
  let msgs: any[];
  try {
    const body = await req.text();
    if (body.length > 20_000) throw new Error("too long");
    msgs = cleanMessages(JSON.parse(body).messages);
  } catch (e) {
    return new Response(String((e as Error).message), { status: 400 });
  }
  client ||= new Anthropic({ maxRetries: 2, timeout: 30_000 });
  const byName = Object.fromEntries(b.tools.map(t => [t.name, t]));
  const enc = new TextEncoder();

  const stream = new ReadableStream({
    async start(ctl) {
      const send = (ev: object) => ctl.enqueue(enc.encode(`data: ${JSON.stringify(ev)}\n\n`));
      let spent = 0, said = false, whole = "";
      const ts = Date.now();                               // signs what Claude says, so tts will voice it
      try {
        for (let round = 0; round < MAX_TOOL_ROUNDS; round++) {
          const s = client!.beta.messages.stream({
            model: MODEL, max_tokens: 2048,                  // room for some thinking plus a short answer
            system: [{ type: "text", text: b.system, cache_control: { type: "ephemeral" } }],
            tools: b.tools, messages: msgs,
            output_config: { effort: EFFORT },
            // If Claude's safety checks decline an answer, the API finishes it on a fallback model.
            betas: ["server-side-fallback-2026-07-01"], fallbacks: "default",
          });
          let first = true;
          for await (const ev of s) {
            if (ev.type === "content_block_delta" && ev.delta.type === "text_delta" && ev.delta.text) {
              // Text after a tool call starts a new sentence: keep a space between them.
              const text = first && said && !/^\s/.test(ev.delta.text) ? " " + ev.delta.text : ev.delta.text;
              first = false; said = true; whole += text;
              send({ type: "text", text, ts, sig: signSaid(slug, ts, whole) });
            }
          }
          const final: any = await s.finalMessage();
          spent += cost(final.usage, final.model || MODEL);
          if (final.stop_reason === "refusal") { const t = (said ? " " : "") + REFUSAL; whole += t; send({ type: "text", text: t, ts, sig: signSaid(slug, ts, whole) }); break; }
          const [echo, finished] = afterFallback(final.content);
          const uses = finished.filter((x: any) => x.type === "tool_use");
          if (!uses.length || final.stop_reason === "max_tokens") break;
          msgs.push({ role: "assistant", content: echo });   // thinking blocks kept, unmodified
          const results = [];
          for (const u of uses) {
            const tool = byName[u.name], err = tool ? invalid(tool, u.input) : "unknown tool";
            if (err) { results.push({ type: "tool_result", tool_use_id: u.id, is_error: true, content: err }); continue; }
            const out = runTool(u.name, u.input, b);
            if (!/^(That email|There is no|unknown)/.test(out)) send({ type: "tool", name: u.name, input: u.input });
            results.push({ type: "tool_result", tool_use_id: u.id, content: out });
          }
          msgs.push({ role: "user", content: results });
        }
      } catch (e: any) {
        const code = e?.status === 429 || e?.status === 529 ? "rate_limited" : "failed";
        console.error("ask failed", e?.status, e?.message);
        send({ type: "error", code });
      } finally {
        send({ type: "done" });
        ctl.close();
        if (spent) {                                        // not atomic: fine for a monthly safety cap
          const now = Number(await spend.get(key) || 0);
          await spend.set(key, String(now + spent)).catch(() => {});
        }
      }
    },
  });
  return new Response(stream, { headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store" } });
};

export const config: Config = {
  path: "/api/bots/:slug/ask",
  method: "POST",
  rateLimit: { windowLimit: 20, windowSize: 60, aggregateBy: ["ip", "domain"] },   // per visitor, per minute
};
