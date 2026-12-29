/** A small Markdown reader: just what chat models actually write. */
export type Span = { text: string; bold?: boolean; italic?: boolean; code?: boolean };
export type Block =
  | { type: 'text' | 'heading' | 'quote'; spans: Span[] }
  | { type: 'item'; marker: string; depth: number; spans: Span[] }
  | { type: 'code'; lang: string; text: string }
  | { type: 'rule' };

export function parseSpans(line: string): Span[] {
  const out: Span[] = [];
  const re = /`([^`]+)`|\*\*(.+?)\*\*|(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])/g;
  let at = 0;
  for (const m of line.matchAll(re)) {
    if (m.index > at) out.push({ text: line.slice(at, m.index) });
    if (m[1] !== undefined) out.push({ text: m[1], code: true });
    else if (m[2] !== undefined) out.push({ text: m[2], bold: true });
    else out.push({ text: m[3]!, italic: true });
    at = m.index + m[0].length;
  }
  if (at < line.length) out.push({ text: line.slice(at) });
  return out;
}

export function parseMarkdown(src: string): Block[] {
  const blocks: Block[] = [];
  const lines = src.replace(/\r/g, '').split('\n');
  let para: string[] = [];
  const flush = () => {
    if (para.length) blocks.push({ type: 'text', spans: parseSpans(para.join('\n')) });
    para = [];
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]!;
    const fence = line.match(/^\s*```\s*(\S*)/);
    if (fence) {
      flush();
      const code: string[] = [];
      // An answer that is still being written has no closing fence yet: show what's there.
      while (++i < lines.length && !/^\s*```\s*$/.test(lines[i]!)) code.push(lines[i]!);
      blocks.push({ type: 'code', lang: fence[1] ?? '', text: code.join('\n') });
      continue;
    }
    const heading = line.match(/^#{1,6}\s+(.*)/);
    const item = line.match(/^(\s*)([-*+•]|\d+[.)])\s+(.*)/);
    const quote = line.match(/^>\s?(.*)/);
    if (!line.trim()) flush();
    else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); blocks.push({ type: 'rule' }); }
    else if (heading) { flush(); blocks.push({ type: 'heading', spans: parseSpans(heading[1]!.replace(/\*\*/g, '')) }); }
    else if (item) {
      flush();
      const marker = /\d/.test(item[2]!) ? item[2]!.replace(')', '.') : '•';
      blocks.push({ type: 'item', marker, depth: Math.min(3, Math.floor(item[1]!.length / 2)), spans: parseSpans(item[3]!) });
    } else if (quote) { flush(); blocks.push({ type: 'quote', spans: parseSpans(quote[1]!) }); }
    else para.push(line);
  }
  flush();
  return blocks;
}
