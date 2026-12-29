/** Browser stand-in: returns a plain gradient instead of an AI picture. */
import { encode } from 'fast-png';

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
export const PAINTER = { name: 'SDXS DreamShaper', bytes: 816_848_997, license: 'OpenRAIL++' };
export async function downloadPainter(onProgress: (fraction: number) => void, signal: AbortSignal) {
  for (let i = 1; i <= 10; i++) {
    if (signal.aborted) throw new Error('aborted');
    onProgress(i / 10);
    await wait(100);
  }
}
export async function deletePainter() {}
export async function paint(_prompt: string): Promise<Uint8Array> {
  await wait(600);
  const n = 128;
  const data = new Uint8Array(n * n * 4);
  for (let i = 0; i < n * n; i++) data.set([60 + (i / (n * n)) * 180, 50 + (i / (n * n)) * 90, 90, 255], i * 4);
  return encode({ data, width: n, height: n, channels: 4, depth: 8 });
}
