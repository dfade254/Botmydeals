/* DEMO ONLY: a pretend server for the shopper version, so the demo works on its own.
   The real server asks Claude to turn what the shopper said into search filters; here simple rules do it.
   The deals are made-up sample stores (window.__SAMPLE_DEALS), never real dispensaries. */
(() => {
  const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const EMPTY = { categories: [], keywords: [], city: "", near_me: false, radius_miles: 0, store: "", kind: "", when: "" };
  const CATS = ["Flower", "Concentrates", "Pre-rolls", "In-store deal", "Online deal", "Raffles", "Gift card"];
  const CAT_WORDS = [["Flower", /\b(flower|bud|buds|eighths?|ounces?|oz|quarters?|smalls|nugs?)\b/],
    ["Concentrates", /\b(concentrates?|wax|dabs?|shatter|rosin|resin|badder|budder|diamonds|sauce|extracts?)\b/],
    ["Pre-rolls", /\b(pre-?rolls?|joints?|blunts?)\b/], ["In-store deal", /\bin[- ]store\b/], ["Online deal", /\b(online|order ahead|pick ?up order)\b/],
    ["Raffles", /\b(raffles?|giveaways?|drawings?)\b/], ["Gift card", /\bgift ?cards?\b/]];
  const CITIES = [["Albuquerque", /\b(albuquerque|abq|burque|duke city)\b/], ["Santa Fe", /\bsanta ?fe\b/], ["Las Cruces", /\b(las )?cruces\b/],
    ["Rio Rancho", /\brio rancho\b/], ["Roswell", /\broswell\b/], ["Farmington", /\bfarmington\b/], ["Taos", /\btaos\b/]];
  const KEYWORDS = /\b(edibles?|gumm(y|ies)|chocolates?|vapes?|carts?|cartridges?|pods?|disposables?|drinks?|beverages?|tinctures?|topicals?|cbd|indica|sativa|hybrid|happy hour|bogo|first[- ]time|veterans?|seniors?)\b/g;
  const STEM = { gummy: "gumm", gummies: "gumm", cartridge: "cart", cartridges: "cart", carts: "cart", pods: "pod", vapes: "vape", edibles: "edible",
    drinks: "drink", beverages: "beverage", veterans: "veteran", seniors: "senior", "first time": "first-time", "first-time": "first-time" };

  // ----- the deals: day offsets from today -> real dates -----
  const iso = n => { const d = new Date(); d.setDate(d.getDate() + n); return d.toLocaleDateString("en-CA"); };
  const DEALS = (window.__SAMPLE_DEALS || []).map((d, i) => ({ id: "demo" + i, kind: d.kind, title: d.title, discount: d.discount,
    description: d.description, fine_print: d.fine_print, brand: "", categories: d.categories, store_name: d.store, city: d.city,
    lat: d.lat, lng: d.lng, starts_at: iso(d.start), ends_at: iso(d.end), repeat_days: d.repeat_days, image: "", url: "" }));
  const STORES = [...new Set(DEALS.map(d => d.store_name))];

  const norm = t => (t || "").toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, " ").trim();
  const stem = w => { w = norm(w); return w.length > 3 && w.endsWith("s") ? w.slice(0, -1) : w; };
  const day = v => (v ? new Date(v + "T12:00") : null);
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  function miles(a, b) {
    const r = x => x * Math.PI / 180, dLa = r(b.lat - a.lat), dLo = r(b.lng - a.lng);
    const h = Math.sin(dLa / 2) ** 2 + Math.cos(r(a.lat)) * Math.cos(r(b.lat)) * Math.sin(dLo / 2) ** 2;
    return 3958.8 * 2 * Math.asin(Math.sqrt(h));
  }
  function windowFor(when) {
    const t = day(iso(0)), wd = t.getDay();        // 0 Sunday ... 6 Saturday
    if (when === "today") return [t, t];
    if (when === "tomorrow") return [addDays(t, 1), addDays(t, 1)];
    if (when === "this_weekend") return wd === 0 ? [t, t] : [addDays(t, (6 - wd + 7) % 7), addDays(t, (6 - wd + 7) % 7 + 1)];
    return null;
  }
  const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

  // The same search the real server runs (dealagent/finder.py).
  function search(f, here) {
    const today = day(iso(0)), win = windowFor(f.when), out = [];
    for (const d of DEALS) {
      const start = day(d.starts_at) || today, end = day(d.ends_at);
      if (!end || end < today) continue;
      if (f.kind && d.kind !== f.kind) continue;
      if (f.categories.length && !f.categories.some(c => d.categories.includes(c))) continue;
      if (f.city && norm(d.city) !== norm(f.city)) continue;
      if (f.store && !norm(d.store_name).includes(norm(f.store))) continue;
      if (win && (end < win[0] || start > win[1])) continue;
      if (win && d.repeat_days) {
        const days = d.repeat_days.split(",").map(x => x.trim()), span = [];
        for (let x = new Date(win[0]); x <= win[1]; x = addDays(x, 1)) span.push(DOW[x.getDay()]);
        if (!span.some(x => days.includes(x))) continue;
      }
      if (f.keywords.length) {
        const text = norm([d.title, d.description, d.brand, d.discount, d.fine_print].join(" ")).split(" ").map(stem).join(" ");
        if (!f.keywords.every(w => text.includes(stem(w)))) continue;
      }
      const r = { ...d };
      if (here) {
        r.miles = Math.round(miles(here, d) * 10) / 10;
        if (f.near_me && f.radius_miles && r.miles > f.radius_miles) continue;
      }
      delete r.lat; delete r.lng; out.push(r);
    }
    if (here && f.near_me) out.sort((a, b) => a.miles - b.miles || a.ends_at.localeCompare(b.ends_at));
    else out.sort((a, b) => a.ends_at.localeCompare(b.ends_at) || a.title.localeCompare(b.title));
    return out.slice(0, 60);
  }

  // ----- what they said -> filters (the real server uses Claude for this) -----
  function understand(said, cur) {
    const s = said.toLowerCase();
    if (/\b(start over|clear|reset|everything|all deals|any deals?|show me all|what'?s (good|on sale)|surprise me)\b/.test(s) &&
        !CAT_WORDS.some(([, re]) => re.test(s)) && !CITIES.some(([, re]) => re.test(s)) && !/near|close/.test(s))
      return { ...EMPTY };
    const f = { ...cur, categories: [...cur.categories], keywords: [...cur.keywords] };
    // A fresh question ("flower in Santa Fe") replaces the search; "what about ..." / "also ..." / "only ..." changes it.
    const cats = CAT_WORDS.filter(([, re]) => re.test(s)).map(([c]) => c);
    const kindSaid = /\b(events?|pop-?ups?|parties|party|happening)\b/.test(s);
    const followUp = /^(what about|how about|and|also|only|just|any|anything|now|ok|okay|instead|actually)\b/.test(s) ||
      (said.trim().split(/\s+/).length <= 3 && !cats.length && !kindSaid);
    const city = (CITIES.find(([, re]) => re.test(s)) || [""])[0];
    const near = /\b(near me|nearby|close( to me| by)?|around (me|here)|closest|nearest|by me)\b/.test(s);
    const store = STORES.find(n => s.includes(n.toLowerCase())) || "";
    const words = [...new Set((s.match(KEYWORDS) || []).map(w => STEM[w] || w))];
    const when = /\btoday|tonight|right now\b/.test(s) ? "today" : /\btomorrow\b/.test(s) ? "tomorrow" : /\bweekend|saturday|sunday\b/.test(s) ? "this_weekend" : "";
    const kind = kindSaid ? "event" : "";
    const radius = (s.match(/within (\d+) miles?/) || [, 0])[1];
    const asksSomething = cats.length || city || near || store || words.length || when || kind;
    if (!followUp && asksSomething) Object.assign(f, { ...EMPTY, categories: [], keywords: [] });
    if (cats.length) f.categories = /\b(also|and|plus)\b/.test(s) && followUp ? [...new Set([...f.categories, ...cats])] : cats;
    if (city) { f.city = city; f.near_me = false; }
    if (near) { f.near_me = true; f.city = ""; if (radius) f.radius_miles = +radius; }
    if (store) f.store = store;
    if (words.length) f.keywords = words;
    if (when) f.when = when;
    if (kind) f.kind = kind;
    if (!asksSomething) return null;
    return f;
  }
  function sayFor(f, n) {
    const what = f.categories.length ? f.categories.map(c => c.toLowerCase().replace(/s$/, "")).join(" and ") + " deals" : f.keywords.length ? f.keywords.join(" ") + " deals" : f.kind === "event" ? "events" : "deals";
    const where = f.store ? ` at ${f.store}` : f.city ? ` in ${f.city}` : f.near_me ? " near you" : "";
    const when = { today: " today", tomorrow: " tomorrow", this_weekend: " this weekend" }[f.when] || "";
    if (!n) return `I couldn't find ${what}${where}${when}. Try another city or fewer filters.`;
    return `Here ${n === 1 ? "is 1" : `are ${n}`} ${n === 1 ? what.replace(/s$/, "") : what}${where}${when}.`;
  }

  const real = window.fetch.bind(window);
  window.fetch = async (url, opts = {}) => {
    const path = String(url).replace(location.origin, "");
    if (!path.startsWith("/api/")) return real(url, opts);
    await new Promise(r => setTimeout(r, 250));
    const b = opts.body ? JSON.parse(opts.body) : {};
    if (path === "/api/me") return json({ store: "DispoHype (demo)", mode: "shopper", server_listening: false, connected: true });
    if (path === "/api/search") { const f = { ...EMPTY, ...(b.filters || {}) }; return json({ filters: f, deals: search(f, f.near_me ? b.here : null) }); }
    if (path === "/api/find") {
      const cur = { ...EMPTY, ...(b.filters || {}) }, f = understand(b.said || "", cur);
      if (!f) return json({ say: "Tell me what you're after, like “flower in Albuquerque”, “pre-rolls near me” or “deals at Sample Shop”.",
                            asking: "", filters: cur, need_location: false, deals: [] });
      if (!Object.keys(EMPTY).some(k => JSON.stringify(f[k]) !== JSON.stringify(EMPTY[k])))
        return json({ say: "Okay, cleared. What are you looking for?", asking: "", filters: f, need_location: false, deals: [] });
      const needLoc = f.near_me && !b.here && !f.city, deals = search(f, f.near_me ? b.here : null);
      return json({ say: needLoc ? "Sure, let me find where you are." : sayFor(f, deals.length), asking: needLoc ? "location" : "",
                    filters: f, need_location: needLoc, deals });
    }
    return json({ detail: "Not in the demo." }, 404);
  };
})();
