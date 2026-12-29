/** Browser stand-in, for looking at the screens without a phone. Not part of the app. */
import type { DeviceInfo } from '../lib/types';

const KEY = 'preview:';
const store = window.localStorage;
const read = <T,>(k: string) => JSON.parse(store.getItem(KEY + k) ?? 'null') as T | null;
const write = (k: string, v: unknown) => store.setItem(KEY + k, JSON.stringify(v));
const pictures = new Map<string, string>();

export function prepareDisk() {}
export const deviceInfo = (): DeviceInfo => ({
  name: 'Browser preview',
  totalMemory: Number(new URLSearchParams(location.search).get('gb') ?? 8) * 1024 ** 3,
  freeStorage: 64e9,
  supported: true,
});
export const freeStorage = () => 64e9;
export const readState = <T,>(name: string) => read<T>(name);
export const writeState = (name: string, value: unknown) => write(name, value);
export const readChats = <T,>(): T[] =>
  Object.keys(store).filter((k) => k.startsWith(`${KEY}chat:`)).map((k) => JSON.parse(store.getItem(k)!) as T);
export const writeChat = (id: string, value: unknown) => write(`chat:${id}`, value);
export const deleteChat = (id: string) => store.removeItem(`${KEY}chat:${id}`);
export function savePicture(id: string, png: Uint8Array): string {
  pictures.set(id, URL.createObjectURL(new Blob([png as Uint8Array<ArrayBuffer>], { type: 'image/png' })));
  return id;
}
export const pictureUri = (name: string) => pictures.get(name) ?? '';
export const deletePicture = (name: string) => { pictures.delete(name); };
export const modelFileName = (id: string) => id.replace(/[^\w.-]+/g, '_');
export const modelUri = (name: string) => name;
export function remove(_uri: string) {}
export function checkModel(_name: string, _bytes: number) {}
export const modelExists = (_name: string) => true;
export function eraseEverything() {
  for (const k of Object.keys(store)) if (k.startsWith(KEY)) store.removeItem(k);
}
