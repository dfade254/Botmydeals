import { Platform } from 'react-native';
import { encode } from 'fast-png';
import { createSdxsTextToImage, download, models, setTelemetryEnabled } from 'react-native-executorch';
import { remove } from './disk';

// This library reports downloads to its makers unless told not to.
setTelemetryEnabled(false);

const variants = models.textToImage.SDXS_512_DREAMSHAPER;
// On Android the CPU version runs on every phone; the graphics-chip one doesn't.
const config = Platform.OS === 'ios' ? variants.COREML_FP16 : variants.XNNPACK_INT8;

export const PAINTER = {
  name: 'SDXS DreamShaper',
  bytes: Platform.OS === 'ios' ? 885_532_712 : 816_848_997,
  license: 'OpenRAIL++',
};

export async function downloadPainter(onProgress: (fraction: number) => void, signal: AbortSignal) {
  await download(config, { onProgress, signal });
}

/** Only call when it's installed: `download` then just looks up where the files are. */
export async function deletePainter() {
  const local = await download(config);
  for (const path of [local.modelPath as string, local.tokenizerPath]) {
    remove(path.startsWith('file://') ? path : `file://${path}`);
  }
}

/** Loads the picture model, makes one picture and frees the memory again. */
export async function paint(prompt: string): Promise<Uint8Array> {
  const local = await download(config); // Already on the phone: only looks up the paths.
  const painter = await createSdxsTextToImage(local);
  try {
    const { data, width, height } = await painter.generate(prompt);
    return encode({ data, width, height, channels: 4, depth: 8 });
  } finally {
    painter.dispose();
  }
}
