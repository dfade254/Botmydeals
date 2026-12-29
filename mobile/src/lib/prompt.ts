import type { Message } from './types.ts';

export type Turn = { role: 'system' | 'user' | 'assistant'; content: string };

/** The conversation as the model sees it: no pictures, no failed answers, roles alternating. */
export function toTurns(messages: Message[], instructions: string): Turn[] {
  const turns: Turn[] = [];
  for (const m of messages) {
    if (m.picture || !m.text.trim()) continue;
    const last = turns[turns.length - 1];
    // Two questions in a row happen when an answer failed. Many chat templates reject that.
    if (last?.role === m.role) last.content += `\n\n${m.text}`;
    else turns.push({ role: m.role, content: m.text });
  }
  while (turns[0]?.role === 'assistant') turns.shift();
  if (instructions.trim()) turns.unshift({ role: 'system', content: instructions.trim() });
  return turns;
}

/**
 * Drops the oldest exchanges until the conversation fits. Instructions and the newest
 * question always stay; `count` measures with the model's own tokenizer.
 */
export async function trimToFit(turns: Turn[], limit: number, count: (t: Turn[]) => Promise<number>): Promise<Turn[]> {
  let kept = turns;
  for (;;) {
    if ((await count(kept)) <= limit) return kept;
    const first = kept[0]?.role === 'system' ? 1 : 0;
    const rest = kept.length - first;
    if (rest <= 1) throw new Error('That message is too long for this model. Try a shorter one.');
    // Cut a quarter at a time so long chats don't need dozens of passes; always start on a question.
    let cut = Math.max(2, Math.floor(rest / 4));
    if (cut % 2) cut++;
    cut = Math.min(cut, rest - 1);
    kept = [...kept.slice(0, first), ...kept.slice(first + cut)];
    if (kept[first]?.role === 'assistant') kept = [...kept.slice(0, first), ...kept.slice(first + 1)];
  }
}

/** Splits `<think>…</think>` out of an answer, for models whose template the engine doesn't parse. */
export function splitThinking(raw: string): { text: string; thinking: string } {
  const open = raw.match(/^\s*<think(?:ing)?>/i);
  if (!open) return { text: raw, thinking: '' };
  const body = raw.slice(open[0].length);
  const close = body.match(/<\/think(?:ing)?>/i);
  if (!close || close.index === undefined) return { text: '', thinking: body.trim() };
  return { thinking: body.slice(0, close.index).trim(), text: body.slice(close.index + close[0].length).trimStart() };
}

const SEXUAL = /\b(nudes?|nudity|naked|nsfw|porn\w*|hentai|sex|sexy|sexual\w*|erotic\w*|topless|bottomless|undress\w*|lingerie|genital\w*|penis|vagina|nipples?|breasts?|boobs?|orgasm\w*|fetish\w*|xxx)\b/i;

/** A basic screen: the picture model has no safety filter of its own. */
export function imagePromptProblem(prompt: string): string | null {
  return SEXUAL.test(prompt) ? 'Sexual pictures aren’t allowed. Try describing something else.' : null;
}
