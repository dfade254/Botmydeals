import type { ModelFile } from './types.ts';

export type Fit = 'fits' | 'tight' | 'too-big' | 'unknown';

/** Working memory on top of the model file: chat context and compute buffers. */
const OVERHEAD = 0.5e9;

export function memoryNeeded(modelBytes: number): number {
  return modelBytes * 1.05 + OVERHEAD;
}

/**
 * Whether a model will run on a phone with this much memory. The system and other apps
 * need the rest: past about 60% the phone starts closing apps, past 75% it closes this one.
 */
export function fitFor(modelBytes: number, totalMemory: number): Fit {
  if (!totalMemory || !modelBytes) return 'unknown';
  const share = memoryNeeded(modelBytes) / totalMemory;
  return share <= 0.6 ? 'fits' : share <= 0.75 ? 'tight' : 'too-big';
}

export const FIT_LABEL: Record<Fit, string> = {
  fits: 'Fits your phone',
  tight: 'May be slow',
  'too-big': 'Too big for this phone',
  unknown: 'Size not checked',
};

/** How much conversation the model can hold at once, in tokens (roughly ¾ of a word). */
export function contextSize(totalMemory: number): number {
  const gb = totalMemory / 1024 ** 3;
  return gb >= 7 ? 8192 : gb >= 3.5 ? 4096 : 2048;
}

/** The most capable model that leaves half the memory free; the smallest one if none does. */
export function recommend(models: ModelFile[], totalMemory: number, freeStorage: number): ModelFile {
  const sorted = [...models].sort((a, b) => a.bytes - b.bytes);
  const ok = sorted.filter((m) => memoryNeeded(m.bytes) <= totalMemory * 0.5 && m.bytes * 1.1 < freeStorage);
  return ok[ok.length - 1] ?? sorted[0]!;
}
