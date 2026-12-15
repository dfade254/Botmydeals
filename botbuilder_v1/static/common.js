// Text formats the owner types, both ways.
// FAQ:     "Q: question" / "A: answer" lines.
// Slides/lessons: blocks separated by a blank line; first line is the title.
function parseFaq(text) {
  const out = []; let cur = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (/^q[:.]/i.test(line)) { cur = { q: line.slice(2).trim(), a: "" }; out.push(cur); }
    else if (/^a[:.]/i.test(line) && cur) cur.a = line.slice(2).trim();
    else if (line && cur) cur.a += (cur.a ? " " : "") + line;
  }
  return out.filter(x => x.q && x.a);
}
function faqToText(faq) { return (faq || []).map(x => `Q: ${x.q}\nA: ${x.a}`).join("\n\n"); }
function parseBlocks(text) {
  return text.split(/\n\s*\n/).map(b => b.trim()).filter(Boolean).map(b => {
    const [title, ...rest] = b.split("\n"); return { title: title.trim(), body: rest.join(" ").trim() };
  });
}
function blocksToText(items) { return (items || []).map(x => `${x.title}\n${x.body}`).join("\n\n"); }
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const body = r.headers.get("content-type")?.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(body?.detail || body || r.statusText);
  return body;
}
