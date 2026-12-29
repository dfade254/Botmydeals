import { Directory, File, Paths } from 'expo-file-system';
import * as Device from 'expo-device';
import type { DeviceInfo } from '../lib/types';

const root = new Directory(Paths.document, 'app');
const chats = new Directory(root, 'chats');
const pictures = new Directory(root, 'pictures');
const weights = new Directory(root, 'gguf');

export function prepareDisk() {
  for (const d of [root, chats, pictures, weights]) d.create({ intermediates: true, idempotent: true });
}

export function deviceInfo(): DeviceInfo {
  const abis = Device.supportedCpuArchitectures ?? [];
  return {
    name: Device.modelName ?? 'This phone',
    totalMemory: Device.totalMemory ?? 0,
    freeStorage: Paths.availableDiskSpace,
    supported: abis.length === 0 || abis.some((a) => /arm64|x86_64|x86-64/i.test(a)),
  };
}

export const freeStorage = () => Paths.availableDiskSpace;

function read<T>(file: File): T | null {
  try {
    return file.exists ? (JSON.parse(file.textSync()) as T) : null;
  } catch {
    return null; // Damaged file: carry on without it.
  }
}

/** Writes beside the old file, then swaps, so a crash mid-write can't lose a chat. */
function write(dir: Directory, name: string, value: unknown) {
  const tmp = new File(dir, `${name}.tmp`);
  tmp.create({ overwrite: true });
  tmp.writeSync(JSON.stringify(value));
  tmp.moveSync(new File(dir, name), { overwrite: true });
}

export const readState = <T,>(name: string) => read<T>(new File(root, `${name}.json`));
export const writeState = (name: string, value: unknown) => write(root, `${name}.json`, value);

export function readChats<T>(): T[] {
  return chats.list().flatMap((f) => {
    const chat = f instanceof File && f.uri.endsWith('.json') ? read<T>(f) : null;
    return chat ? [chat] : [];
  });
}
export const writeChat = (id: string, value: unknown) => write(chats, `${id}.json`, value);
export const deleteChat = (id: string) => remove(new File(chats, `${id}.json`).uri);

export function savePicture(id: string, png: Uint8Array): string {
  const f = new File(pictures, `${id}.png`);
  f.create({ overwrite: true });
  f.writeSync(png);
  return `${id}.png`;
}
// Names, not paths, are stored: iOS moves the app's folder on every update.
export const pictureUri = (name: string) => new File(pictures, name).uri;
export const deletePicture = (name: string) => remove(pictureUri(name));

export const modelFileName = (id: string) => id.replace(/[^\w.-]+/g, '_');
export const modelUri = (name: string) => new File(weights, name).uri;

export function remove(uri: string) {
  const f = new File(uri);
  if (f.exists) f.delete();
}

/** Throws if a finished download isn't a complete model. */
export function checkModel(name: string, bytes: number) {
  const f = new File(weights, name);
  if (!f.exists) throw new Error('The download didn’t save. Try again.');
  if (f.size !== bytes) throw new Error('The download is incomplete. Try again.');
  const h = f.open();
  try {
    if (String.fromCharCode(...h.readBytesSync(4)) !== 'GGUF') throw new Error('That file isn’t a chat model.');
  } finally {
    h.close();
  }
}
export const modelExists = (name: string) => new File(weights, name).exists;

export function eraseEverything() {
  if (root.exists) root.delete();
  prepareDisk();
}
