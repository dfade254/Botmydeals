/** Checks the links the app depends on against the real Hugging Face. Run: npm run test:live */
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CATALOG } from '../src/lib/catalog.ts';
import { bestFile, listFiles, searchModels } from '../src/lib/hub.ts';

for (const m of CATALOG) {
  test(`${m.name}: downloads, is the size we say, and is a GGUF model`, async () => {
    const res = await fetch(m.url, { headers: { Range: 'bytes=0-3' } });
    assert.equal(res.status, 206);
    assert.equal(await res.text(), 'GGUF');
    assert.equal(Number(res.headers.get('content-range')?.split('/')[1]), m.bytes);
  });
}

test('search finds models and a usable version of one', async () => {
  const found = await searchModels('qwen3.5 2b');
  assert.ok(found.length > 3);
  const best = bestFile(await listFiles(found[0]!.repo));
  assert.ok(best && best.bytes > 1e8);
});
