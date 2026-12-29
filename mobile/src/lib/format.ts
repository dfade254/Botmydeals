export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 MB';
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  return `${Math.max(1, Math.round(bytes / 1e6))} MB`;
}

/** Phones report a little less than the memory on the box; round up to the size people know. */
export function formatMemory(bytes: number): string {
  if (!bytes) return 'Unknown';
  const gb = bytes / 1024 ** 3;
  const sizes = [2, 3, 4, 6, 8, 10, 12, 16, 18, 24, 32];
  return `${sizes.find((s) => gb <= s + 0.05) ?? Math.ceil(gb)} GB`;
}

export function percent(received: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(100, Math.floor((received / total) * 100)));
}

export function titleFrom(text: string): string {
  const line = text.trim().replace(/\s+/g, ' ');
  return line.length > 42 ? `${line.slice(0, 41).trimEnd()}…` : line || 'New chat';
}

export function ago(then: number, now = Date.now()): string {
  const min = Math.floor((now - then) / 60000);
  if (min < 1) return 'Just now';
  if (min < 60) return `${min} min ago`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h} hr ago`;
  const d = Math.floor(h / 24);
  return d === 1 ? 'Yesterday' : d < 7 ? `${d} days ago` : new Date(then).toLocaleDateString();
}

let counter = 0;
export function newId(): string {
  counter = (counter + 1) % 1e6;
  return `${Date.now().toString(36)}-${counter.toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}
