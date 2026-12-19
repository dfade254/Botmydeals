/* DEMO ONLY: a pretend server for the brand version, so the demo works on its own. It walks through
   the same questions as the real agent (product, type, details, where to buy, how long to feature it)
   with simple rules where the real agent uses Claude. Nothing here is posted anywhere. */
(() => {
  const FULL = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const NUM = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
    twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90, hundred: 100 };
  const today = () => { const t = new Date(); t.setHours(12, 0, 0, 0); return t; };
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const nextDow = i => addDays(today(), (i - today().getDay() + 7) % 7);
  const fmt = s => new Date(s + "T12:00").toLocaleDateString("en-US", { weekday: "long", month: "short", day: "numeric" });
  const titleCase = s => s.replace(/\b[a-z]/g, c => c.toUpperCase());
  const sentence = s => { s = s.trim().replace(/\s+/g, " "); if (!s) return s; s = s[0].toUpperCase() + s.slice(1); return /[.!?]$/.test(s) ? s : s + "."; };
  const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const SKIP = /^(none|no|nope|nah|nothing|skip|n\/?a|not really|no thanks)\b/i;
  const YES = /^(yes|yep|yeah|yup|post|post it|feature|feature it|looks good|confirm|do it|go ahead|sounds good)\b/i;
  // "thirty five" -> 35, "35" -> 35
  const words = t => { let n = 0, hit = false; for (const w of t.toLowerCase().split(/[\s-]+/)) if (w in NUM) { n += NUM[w]; hit = true; } else if (/^\d+(\.\d+)?$/.test(w)) { n += +w; hit = true; } return hit ? n : null; };

  const TYPES = [["Vapes", /\b(pods?|carts?|cartridges?|vapes?|disposables?|all[- ]in[- ]ones?)\b/], ["Pre-rolls", /\b(pre-?rolls?|joints?|blunts?|infused rolls?)\b/],
    ["Edibles", /\b(gumm\w*|edibles?|chocolates?|chews?|mints?|candies|baked goods?)\b/], ["Beverages", /\b(drinks?|beverages?|sodas?|seltzers?|shots?)\b/],
    ["Concentrates", /\b(concentrates?|wax|dabs?|shatter|rosin|resin|badder|budder|diamonds|sauce)\b/], ["Tinctures", /\b(tinctures?|drops)\b/],
    ["Topicals", /\b(topicals?|lotions?|balms?|creams?|salves?)\b/], ["Accessories", /\b(batter(y|ies)|grinders?|rigs?|pipes?|papers|lighters?)\b/],
    ["Flower", /\b(flower|eighths?|ounces?|oz|buds?|smalls|quarters?)\b/]];
  const typeIn = t => (TYPES.find(([name, re]) => re.test(t.toLowerCase()) || t.toLowerCase().includes(name.toLowerCase())) || [""])[0];

  function parseEnd(text) {
    const s = text.toLowerCase(), t = today();
    if (/\b(no end|until further notice|ongoing|indefinitely)\b/.test(s)) return { end: addDays(t, 30), open: true };
    if (/\b(today|tonight)\b/.test(s)) return { end: t };
    if (/\btomorrow\b/.test(s)) return { end: addDays(t, 1) };
    if (/\b(end of (the )?month|month end|all month|this month)\b/.test(s)) return { end: new Date(t.getFullYear(), t.getMonth() + 1, 0, 12) };
    if (/\b(end of (the )?week|this weekend|weekend)\b/.test(s)) return { end: nextDow(0) };
    const n = s.match(/\b(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten)\s+(day|week|month)s?\b/);
    if (n) { const k = NUM[n[1]] || +n[1]; return { end: n[2] === "day" ? addDays(t, k) : n[2] === "week" ? addDays(t, 7 * k) : addDays(t, 30 * k) }; }
    const md = s.match(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?/);
    if (md) { const d = new Date(t.getFullYear(), MONTHS.indexOf(md[1].slice(0, 3)), +md[2], 12); if (d < t) d.setFullYear(d.getFullYear() + 1); return { end: d }; }
    const num = s.match(/\b(\d{1,2})\/(\d{1,2})\b/);
    if (num) { const d = new Date(t.getFullYear(), +num[1] - 1, +num[2], 12); if (d < t) d.setFullYear(d.getFullYear() + 1); return { end: d }; }
    const dow = s.match(/\b(sunday|monday|tuesday|wednesday|thursday|friday|saturday)\b/);
    if (dow) return { end: nextDow(FULL.indexOf(dow[1])) };
    return null;
  }

  function flagsIn(text) {
    const s = text.toLowerCase(), f = [];
    if (/anxiety|sleep|pain|cure|heal|medical|insomnia|depress|relief|relax you|stress/.test(s)) f.push("Health claim: describe the product, not what it does for you.");
    if (/kids?|cartoon|candy land|toy/.test(s)) f.push("Wording that could appeal to minors.");
    if (/wrecked|blazed|faded|get high|couch ?lock/.test(s)) f.push("Wording that encourages overconsumption: keep it factual.");
    return f;
  }

  // The first thing they say: the product, plus anything else they mentioned.
  function newProduct(said) {
    const s = said.toLowerCase();
    let price = "";
    const pd = said.match(/\$\s?(\d+(?:\.\d{2})?)/) || said.match(/\b([\w -]+?)\s+dollars?\b/i);
    if (pd) { const v = /^\d/.test(pd[1]) ? +pd[1] : words(pd[1].split(/,|\bfor\b|\bat\b/).pop()); if (v) price = `$${v}`; }
    const pct = s.match(/(\d{1,2}(?:\.\d)?)\s*(%|percent)\s*(thc|cbd)?/), mg = s.match(/(\d+)\s*(mg|milligrams?)/);
    const thc = pct ? `${pct[1]}% ${(pct[3] || "thc").toUpperCase()}` : mg ? `${mg[1]}mg THC` : "";
    const g = s.match(/\b(\d+(?:\.\d+)?|one|two|half(?: a)?|a)\s*(g|grams?)\b/), pack = s.match(/\b(\d+|two|five|ten)[- ]pack\b/);
    const size = /\beighth\b/.test(s) ? "3.5g" : g ? `${/half/.test(g[1]) ? "0.5" : NUM[g[1]] || g[1]}g` : pack ? `${NUM[pack[1]] || pack[1]}-pack` : "";
    const strain = (s.match(/\b(indica|sativa|hybrid|cbd)\b/) || [, ""])[1];
    let name = said.split(/,|\.\s|\bat\b|\bfor\b|\bthat\b|\bwith\b/i)[0]
      .replace(/^(we'?re|we are|i'?m|i want to|i'd like to|let'?s)\s+/i, "").replace(/^(featuring|feature|post|posting|introducing|launching|we have|we got)\s+/i, "")
      .replace(/^(our|the|a|an|new)\s+/i, "").replace(/^(new)\s+/i, "")
      .replace(/\b(\d+(?:\.\d+)?|one|half(?: a)?)\s*(g|grams?)\b/i, m => `${/half/i.test(m) ? "0.5" : NUM[m.split(/\s/)[0].toLowerCase()] || parseFloat(m)}g`)
      .replace(/\s*\d+(\.\d)?\s*(%|percent).*$/i, "").replace(/\s*\$\s?\d+.*$/, "").trim();
    if (!name || name.split(" ").length > 9) return null;
    return {
      name: titleCase(name).replace(/(\d)G\b/g, "$1g").slice(0, 80), product_type: typeIn(said), strain: strain ? titleCase(strain).replace("Cbd", "CBD") : "",
      size, thc, price, description: "", where_to_buy: "", start_date: iso(today()), end_date: iso(today()), compliance_flags: flagsIn(said),
    };
  }

  let conv = { asking: "", told: {}, skipped: {} };
  const reset = () => { conv = { asking: "", told: {}, skipped: {} }; };

  function nextQuestion(p) {
    if (!p.product_type && !conv.skipped.product_type) return ["product_type", "What type of product is it? Tap one or say it."];
    if (!p.description && !conv.skipped.description) return ["description", "Give me a short description shoppers will see. Flavor, aroma, strain, that kind of thing."];
    if (!p.where_to_buy && !conv.skipped.where_to_buy) return ["where_to_buy", "Where can shoppers find it? Name the dispensaries, or say all our retailers."];
    if (!conv.told.end) return ["end_date", "How long should we feature it? A week, two weeks, the end of the month?"];
    return ["", ""];
  }
  function wrapUp(p) {
    const flag = (p.compliance_flags || []).length ? " Heads up: I flagged some wording, so DispoHype will review it before it shows." : "";
    const bits = [p.size, p.thc, p.price].filter(Boolean).join(", ");
    return `All set: ${p.name}${bits ? ` (${bits})` : ""}, featured until ${fmt(p.end_date)}.${flag} Add a product photo if you like, then say feature it or tap Feature.`;
  }
  function addFlags(p, text) { for (const f of flagsIn(text)) if (!p.compliance_flags.includes(f)) p.compliance_flags.push(f); }

  function talk(body) {
    const said = String(body.said || "").trim();
    const posts = (body.posts || []).map(p => ({ ...p, compliance_flags: [...(p.compliance_flags || [])] }));
    const out = (say, asking = "") => { conv.asking = asking; return { action: "draft", asking, say, posts }; };
    if (!posts.length && conv.asking !== "product") reset();

    if (posts.length && YES.test(said)) {
      reset();
      return { action: "publish", asking: "", say: "Done. In the real app it's now featured on DispoHype.", posts,
        published: { ok: true, results: posts.map(p => ({ title: p.name, posted: true, id: "demo", review: !!(p.compliance_flags || []).length })) } };
    }
    if (/^(cancel|scrap|start over|never ?mind|delete (it|that))\b/i.test(said)) { reset(); return { action: "cancel", asking: "", say: "Okay, scrapped. Tap the mic when you've got the next one.", posts: [] }; }

    const p = posts[posts.length - 1];
    const pr = said.match(/\bmake it \$?\s?(\d+(?:\.\d{2})?)\b/i);
    if (p && pr) { p.price = `$${pr[1]}`; const [k, q] = nextQuestion(p); return out(`Price is now ${p.price}. ${q || wrapUp(p)}`, k); }

    if (p && /^i filled in the .* myself\.?$/i.test(said)) {
      if (conv.asking === "end_date") conv.told.end = true;
      else if (conv.asking && !p[conv.asking]) conv.skipped[conv.asking] = true;
      const [k, q] = nextQuestion(p); return out(`Thanks. ${q || wrapUp(p)}`, k);
    }

    if (p && conv.asking && conv.asking !== "product") {
      const skip = SKIP.test(said), clean = said.replace(/^(um+|uh+|so|ok(ay)?|yeah|well)[,\s]+/i, "");
      if (conv.asking === "product_type") {
        const t = typeIn(said);
        if (!t && !skip) return out("Sorry, which type? Flower, pre-rolls, vapes, concentrates, edibles, beverages, tinctures, topicals or accessories.", "product_type");
        if (t) p.product_type = t; else conv.skipped.product_type = true;
        const [k, q] = nextQuestion(p); return out(`${t ? `${t}, got it.` : "Okay."} ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "description") {
        if (skip) conv.skipped.description = true;
        let note = "";
        if (!skip) {
          p.description = sentence(clean.replace(/^(the )?description( is|:)?\s*/i, "").replace(/^(it'?s|it is)\s+/i, "")).slice(0, 500);
          const before = p.compliance_flags.length; addFlags(p, said);
          if (p.compliance_flags.length > before) note = " Heads up: health claims can't be advertised, so I flagged it. Reword it on the card, or DispoHype will review it first.";
        } else conv.skipped.description = true;
        const [k, q] = nextQuestion(p); return out(`${skip ? "No description, that's fine." : "Got it."}${note} ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "where_to_buy") {
        if (skip) conv.skipped.where_to_buy = true;
        else p.where_to_buy = sentence(clean.replace(/^(you can (find|get) it|it'?s|available)\s+(at|in|on)?\s*/i, "")).replace(/\.$/, "").slice(0, 300);
        const [k, q] = nextQuestion(p); return out(`${skip ? "Okay." : "Added."} ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "end_date") {
        const r = parseEnd(said);
        if (!r) return out("Sorry, I didn't catch that. How long should we feature it? For example: two weeks, or the end of the month.", "end_date");
        p.end_date = iso(r.end); conv.told.end = true;
        const [k, q] = nextQuestion(p);
        return out(q ? `Featured until ${fmt(p.end_date)}. ${q}` : wrapUp(p), k);
      }
    }

    const made = newProduct(said);
    if (!made) {
      if (p) { const [k, q] = nextQuestion(p); return out(`Sorry, I didn't follow that. ${q || "Want me to feature it, or change something?"}`, k); }
      return out("What product are you featuring? For example: Blue Dream 1 gram pod, 85% THC.", "product");
    }
    reset(); posts.push(made);
    const [k, q] = nextQuestion(made);
    const typed = made.product_type ? ` I put it under ${made.product_type}.` : "";
    return out(`Got it: ${made.name}.${typed} ${q || wrapUp(made)}`, k);
  }

  window.fetch = async (url, opts = {}) => {
    await new Promise(r => setTimeout(r, 500));
    const body = opts.body && typeof opts.body === "string" ? JSON.parse(opts.body) : {};
    if (url === "/api/me") return json({ store: "Brand (demo)", mode: "brand", server_listening: false, connected: true });
    if (url === "/api/talk") return json(talk(body));
    if (url === "/api/publish") {
      reset();
      return json({ ok: true, results: (body.posts || []).map(p => ({ title: p.name, posted: true, id: "demo", review: !!(p.compliance_flags || []).length })) });
    }
    return json({ detail: "Not in the demo." }, 404);
  };
})();
