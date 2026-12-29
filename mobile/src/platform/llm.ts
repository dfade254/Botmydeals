import { Platform } from 'react-native';
import { initLlama, type LlamaContext } from 'llama.rn';
import { splitThinking, trimToFit, type Turn } from '../lib/prompt';

export type LoadOptions = { path: string; contextSize: number; useGpu: boolean };
export type ReplyOptions = { temperature: number; thinking: boolean };
export type Partial = { text: string; thinking: string };
export type Reply = Partial & { stopped: boolean; cutOff: boolean; tokensPerSecond: number };

const MAX_REPLY = 2048;

let context: LlamaContext | null = null;
let loadedKey = '';
let ctxSize = 0;
// Loading and unloading take turns: two models in memory at once would crash the phone.
let queue: Promise<unknown> = Promise.resolve();
function inTurn<T>(job: () => Promise<T>): Promise<T> {
  const run = queue.then(job, job);
  queue = run.catch(() => {});
  return run;
}

async function release() {
  const old = context;
  context = null;
  loadedKey = '';
  await old?.release();
}

export const unloadModel = () => inTurn(release);

export const loadModel = (o: LoadOptions, onProgress: (pct: number) => void) => inTurn(async () => {
  const key = JSON.stringify(o);
  if (context && loadedKey === key) return;
  await release();
  try {
    context = await initLlama({
      model: o.path,
      n_ctx: o.contextSize,
      n_batch: 512,
      n_parallel: 1,
      // iPhones run models on the graphics chip. On Android only some chips can, so it's a setting.
      n_gpu_layers: Platform.OS === 'ios' || o.useGpu ? 99 : 0,
    }, onProgress);
  } catch (e) {
    console.warn('Model failed to load', e);
    throw new Error('This model couldn’t start. It may be too big for the free memory on your phone: close other apps, or pick a smaller model.');
  }
  loadedKey = key;
  ctxSize = o.contextSize;
});

export async function reply(turns: Turn[], o: ReplyOptions, onPartial: (p: Partial) => void): Promise<Reply> {
  const ctx = context;
  if (!ctx) throw new Error('No model is loaded.');
  const template = { jinja: true, enable_thinking: o.thinking, reasoning_format: 'auto' as const };
  const room = Math.min(MAX_REPLY, Math.floor(ctxSize / 2));
  const fitted = await trimToFit(turns, ctxSize - room, async (t) => {
    const { prompt } = await ctx.getFormattedChat(t, null, template);
    return (await ctx.tokenize(prompt)).tokens.length;
  });

  let raw = '';
  const parts = (content: string | undefined, reasoning: string | undefined, fallback: string): Partial => {
    const split = splitThinking(content || reasoning ? content ?? '' : fallback);
    return { text: split.text, thinking: reasoning?.trim() || split.thinking };
  };
  const result = await ctx.completion(
    { messages: fitted, ...template, n_predict: room, temperature: o.temperature, top_p: 0.95, min_p: 0.05 },
    (d) => {
      raw += d.token;
      onPartial(parts(d.content, d.reasoning_content, raw));
    },
  );
  return {
    ...parts(result.content, result.reasoning_content, result.text || raw),
    stopped: result.interrupted,
    cutOff: !result.interrupted && (result.context_full || result.stopped_limit > 0),
    tokensPerSecond: result.timings?.predicted_per_second ?? 0,
  };
}

export const stopReply = async () => { await context?.stopCompletion(); };
