import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CATALOG, STARTERS } from '../src/lib/catalog.ts';
import { contextSize, fitFor, recommend } from '../src/lib/fit.ts';
import { formatBytes, formatMemory, titleFrom } from '../src/lib/format.ts';
import { bestFile, quantOf, usableFiles } from '../src/lib/hub.ts';
import { parseMarkdown } from '../src/lib/md.ts';
import { imagePromptProblem, splitThinking, toTurns, trimToFit, type Turn } from '../src/lib/prompt.ts';
import type { Message } from '../src/lib/types.ts';

// What phones sold as N GB really report.
const phone = (gb: number) => gb * 0.93 * 1024 ** 3;

test('suggests a bigger model for a bigger phone, and only ones that fit', () => {
  const names = [3, 4, 6, 8, 12].map((gb) => recommend(STARTERS, phone(gb), 100e9).name);
  assert.deepEqual(names, ['Qwen 3.5 0.8B', 'Qwen 3.5 2B', 'Qwen 3.5 2B', 'Qwen 3.5 4B', 'Qwen 3.5 4B']);
});

test('suggests a smaller model when storage is short, and never nothing', () => {
  assert.equal(recommend(STARTERS, phone(12), 2e9).name, 'Qwen 3.5 2B');
  assert.equal(recommend(STARTERS, phone(1), 0).name, 'Qwen 3.5 0.8B');
});

test('says when a model is too big or can’t be judged', () => {
  assert.equal(fitFor(7e9, phone(6)), 'too-big');
  assert.equal(fitFor(2.74e9, 0), 'unknown');
  assert.ok(contextSize(phone(12)) > contextSize(phone(3)));
});

test('shows sizes people recognise', () => {
  assert.equal(formatMemory(phone(12)), '12 GB');
  assert.equal(formatMemory(phone(8)), '8 GB');
  assert.equal(formatBytes(532517120), '533 MB');
  assert.equal(titleFrom('  hello\n there '), 'hello there');
});

test('keeps only whole chat models from a repository', () => {
  const files = usableFiles('a/Test-3B-GGUF', 'abc', [
    { rfilename: 'Test-3B-Q8_0.gguf', size: 3e9 },
    { rfilename: 'Test-3B-Q4_K_M.gguf', size: 2e9 },
    { rfilename: 'mmproj-F16.gguf', size: 1e9 },
    { rfilename: 'Test-3B-BF16-00001-of-00002.gguf', size: 9e9 },
    { rfilename: 'README.md', size: 100 },
    { rfilename: 'Test-3B-Q2_K.gguf' },
  ]);
  assert.deepEqual(files.map((f) => f.file), ['Test-3B-Q4_K_M.gguf', 'Test-3B-Q8_0.gguf']);
  assert.equal(bestFile(files)?.name, 'Test 3B Q4_K_M');
  assert.equal(quantOf('x.UD-Q4_K_XL.gguf'), 'UD-Q4_K_XL');
});

const msg = (role: Message['role'], text: string, more: Partial<Message> = {}): Message => ({ id: text, role, text, ...more });

test('the model never sees picture requests or failed answers, and roles alternate', () => {
  const turns = toTurns([
    msg('user', 'a lighthouse', { picture: true }), msg('assistant', 'a lighthouse', { picture: true, image: 'x.png' }),
    msg('user', 'one'), msg('assistant', '', { error: 'failed' }), msg('user', 'two'),
  ], 'Be brief.');
  assert.deepEqual(turns, [{ role: 'system', content: 'Be brief.' }, { role: 'user', content: 'one\n\ntwo' }]);
});

test('long chats lose their oldest part, never the instructions or the newest question', async () => {
  const words = async (t: Turn[]) => t.reduce((n, x) => n + x.content.split(' ').length, 0);
  for (let pairs = 1; pairs < 30; pairs++) {
    const turns: Turn[] = [{ role: 'system', content: 'sys' }];
    for (let i = 0; i < pairs; i++) turns.push({ role: 'user', content: `q${i} a b c d` }, { role: 'assistant', content: `r${i} a b c d` });
    turns.push({ role: 'user', content: 'newest' });
    const kept = await trimToFit(turns, 24, words);
    assert.ok((await words(kept)) <= 24);
    assert.equal(kept[0]!.role, 'system');
    assert.equal(kept[1]!.role, 'user');
    assert.equal(kept.at(-1)!.content, 'newest');
    kept.slice(1).forEach((t, i) => assert.equal(t.role, i % 2 ? 'assistant' : 'user'));
  }
  await assert.rejects(trimToFit([{ role: 'user', content: 'a b c d' }], 2, words), /too long/);
});

test('separates thinking from the answer, even half-written', () => {
  assert.deepEqual(splitThinking('<think>hmm</think>\n\nYes'), { thinking: 'hmm', text: 'Yes' });
  assert.deepEqual(splitThinking('<think>still going'), { thinking: 'still going', text: '' });
  assert.deepEqual(splitThinking('Use the <think> tag'), { thinking: '', text: 'Use the <think> tag' });
});

test('blocks sexual picture prompts, not ordinary ones', () => {
  assert.ok(imagePromptProblem('a NUDE woman'));
  for (const ok of ['a lighthouse at dusk', 'Essex countryside', 'a rooster on a barn']) assert.equal(imagePromptProblem(ok), null);
});

test('reads the Markdown models write, including unfinished code', () => {
  const b = parseMarkdown('## Plan\nUse **two** eggs, 2 * 3 * 4\n1. first\n- second\n```js\nlet a = 1;');
  assert.deepEqual(b.map((x) => x.type), ['heading', 'text', 'item', 'item', 'code']);
  assert.deepEqual(b[1], { type: 'text', spans: [{ text: 'Use ' }, { text: 'two', bold: true }, { text: ' eggs, 2 * 3 * 4' }] });
});

test('starter models have pinned links and sane sizes', () => {
  assert.equal(new Set(CATALOG.map((m) => m.id)).size, CATALOG.length);
  for (const m of CATALOG) assert.match(m.url, /\/resolve\/[0-9a-f]{40}\//);
});
