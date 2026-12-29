/** Browser stand-in: no AI runs here, it only streams a fixed sample answer. */
import type { Turn } from '../lib/prompt';
import type { LoadOptions, Partial, Reply, ReplyOptions } from './llm';

const SAMPLE = `*Sample answer. The browser preview doesn’t run a model.*

Here’s a **simple plan** for the week:

1. Pick three meals and write one shopping list
2. Cook the rice and beans on Sunday
3. Keep Thursday free for leftovers

\`\`\`text
Rice  2 cups
Beans 1 can
\`\`\`

Want me to add prices?`;

let stop = false;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
export const unloadModel = async () => {};
export const loadModel = async (_o: LoadOptions, onProgress: (pct: number) => void) => {
  for (const p of [20, 60, 100]) { onProgress(p); await wait(120); }
};
export async function reply(_turns: Turn[], o: ReplyOptions, onPartial: (p: Partial) => void): Promise<Reply> {
  stop = false;
  const thinking = o.thinking ? 'The person wants something short and practical.' : '';
  let text = '';
  for (const word of SAMPLE.split(/(?<=\s)/)) {
    if (stop) break;
    text += word;
    onPartial({ text, thinking });
    await wait(25);
  }
  return { text, thinking, stopped: stop, cutOff: false, tokensPerSecond: 0 };
}
export const stopReply = async () => { stop = true; };
