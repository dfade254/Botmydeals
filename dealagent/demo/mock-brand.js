/* DEMO ONLY: a pretend server for the brand version, so the demo works on its own. It walks through
   the same questions as the real agent (product, type, details, where to buy)
   with simple rules where the real agent uses Claude. Nothing here is posted anywhere. */
(() => {
  const NUM = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
    twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90, hundred: 100 };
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
      size, thc, price, description: "", where_to_buy: [], compliance_flags: flagsIn(said),
    };
  }

  // ----- where to buy: match what they say to New Mexico's licensed dispensaries -----
  const LIST = (window.__NM_DISPENSARIES || []).map(d => ({ ...d, label: d.city ? `${d.name} — ${d.city}` : d.name }));
  const EVERYWHERE = "All our retailers";
  const norm = t => t.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, " ").trim();
  const NAMES = [...new Set(LIST.map(d => norm(d.name)))];
  // "Ultra Health and R. Greenleaf in Albuquerque" -> ["Ultra Health", "R. Greenleaf in Albuquerque"]
  const saidPlaces = t => t.replace(/^(you can (find|get) (it|them)|it'?s|they'?re|available|we'?re|sold)\s+(at|in|on)?\s*/i, "")
    .split(/,|\band\b|&|\bplus\b/i).map(x => x.trim().replace(/^(at|the)\s+/i, "").replace(/[.!]$/, "")).filter(x => x.length > 1);
  function closest(n) {           // a forgiving match for names heard by a mic
    let best = null, score = 0;
    for (const c of NAMES) {
      const a = new Set(n.split(" ")), b = new Set(c.split(" "));
      const s = c === n ? 2 : c.startsWith(n) || n.startsWith(c) ? 1.5 : [...a].filter(w => b.has(w)).length / Math.max(a.size, b.size);
      if (s > score) { score = s; best = c; }
    }
    return score >= 0.6 ? best : null;
  }
  function matchWhere(items) {
    const out = [];
    for (const it of items) {
      if (/^(all|every)\b.*\b(retailers?|stores?|dispensar)|^everywhere\b/i.test(it)) return [EVERYWHERE];
      const [name, city = ""] = it.split(/\s+in\s+|\s+—\s+/i);
      const c = closest(norm(name));
      const hits = c ? LIST.filter(d => norm(d.name) === c && (!city || norm(d.city) === norm(city))) : [];
      const cityOnly = !hits.length ? LIST.filter(d => norm(d.city) === norm(it.replace(/^(all|every)\s+(stores?|dispensaries)\s+in\s+/i, ""))) : [];
      for (const f of hits.length ? hits.map(d => d.label) : cityOnly.length ? cityOnly.map(d => d.label) : [it.replace(/\b\w/g, x => x.toUpperCase())])
        if (!out.includes(f)) out.push(f);
    }
    return out;
  }
  const whereSay = list => list[0] === EVERYWHERE ? "all your retailers" : list.length > 3 ? `${list.length} dispensaries` : list.join(", ");

  let conv = { asking: "", told: {}, skipped: {} };
  const reset = () => { conv = { asking: "", told: {}, skipped: {} }; };

  function nextQuestion(p) {
    if (!p.product_type && !conv.skipped.product_type) return ["product_type", "What type of product is it? Tap one or say it."];
    if (!p.description && !conv.skipped.description) return ["description", "Give me a short description shoppers will see. Flavor, aroma, strain, that kind of thing."];
    if (!conv.told.where && !conv.skipped.where_to_buy) return ["where_to_buy", p.where_to_buy.length
      ? `I've got ${whereSay(p.where_to_buy)}. Any other dispensaries? Say them, or search the list, then tap Done.`
      : "Where can shoppers find it? Say the dispensaries, or search New Mexico's list below."];
    return ["", ""];
  }
  function wrapUp(p) {
    const flag = (p.compliance_flags || []).length ? " Heads up: I flagged some wording, so DispoHype will review it before it shows." : "";
    const bits = [p.size, p.thc, p.price].filter(Boolean).join(", ");
    const where = p.where_to_buy.length ? ` At ${whereSay(p.where_to_buy)}.` : "";
    return `All set: ${p.name}${bits ? ` (${bits})` : ""}.${where}${flag} Add a product photo if you like, then say feature it or tap Feature.`;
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
      if (conv.asking === "where_to_buy") conv.told.where = true;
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
        if (/^(done|that'?s (it|all)|all set|next|no more)\b/i.test(said) || /^done with where/i.test(said) || (skip && p.where_to_buy.length)) {
          conv.told.where = true; const [k, q] = nextQuestion(p); return out(q || wrapUp(p), k);
        }
        if (skip) { conv.skipped.where_to_buy = true; const [k, q] = nextQuestion(p); return out(`Okay. ${q || wrapUp(p)}`, k); }
        const found = matchWhere(saidPlaces(clean));
        if (!found.length) return out("Sorry, which dispensaries? Say their names, or search the list below.", "where_to_buy");
        p.where_to_buy = found[0] === EVERYWHERE ? [EVERYWHERE] : [...p.where_to_buy.filter(v => v !== EVERYWHERE), ...found.filter(f => !p.where_to_buy.includes(f))];
        if (found[0] === EVERYWHERE) { conv.told.where = true; const [k, q] = nextQuestion(p); return out(`All your retailers, got it. ${q || wrapUp(p)}`, k); }
        return out(`Added ${whereSay(found)}. Any others? Say them, search the list, or tap Done.`, "where_to_buy");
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
    if (url === "/api/dispensaries") return json({ dispensaries: LIST });
    if (url === "/api/publish") {
      reset();
      return json({ ok: true, results: (body.posts || []).map(p => ({ title: p.name, posted: true, id: "demo", review: !!(p.compliance_flags || []).length })) });
    }
    return json({ detail: "Not in the demo." }, 404);
  };
})();
