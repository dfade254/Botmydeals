/* DEMO ONLY: a pretend server inside the page, so the demo works on its own. It walks through the
   same questions as the real agent (deal, description, fine print, when it expires), with simple
   rules where the real agent uses Claude. Nothing here is posted anywhere. */
(() => {
  const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const FULL = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const NUM = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  const today = () => { const t = new Date(); t.setHours(12, 0, 0, 0); return t; };
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const nextDow = i => addDays(today(), (i - today().getDay() + 7) % 7);
  const fmt = s => new Date(s + "T12:00").toLocaleDateString("en-US", { weekday: "long", month: "short", day: "numeric" });
  const titleCase = s => s.replace(/\b\w/g, c => c.toUpperCase());
  const sentence = s => { s = s.trim().replace(/\s+/g, " "); if (!s) return s; s = s[0].toUpperCase() + s.slice(1); return /[.!?]$/.test(s) ? s : s + "."; };
  const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const SKIP = /^(none|no|nope|nah|nothing|skip|n\/?a|no fine print|no description|not really|that's it|that is it|no thanks)\b/i;
  const YES = /^(yes|yep|yeah|yup|post|post it|looks good|confirm|do it|go ahead|sounds good)\b/i;

  // When something ends: "Sunday", "end of the month", "December 31st", "12/31", "in two weeks"...
  function parseEnd(text) {
    const s = text.toLowerCase();
    const t = today();
    if (/\b(no end|until further notice|ongoing|doesn'?t expire|never expires|no expiration)\b/.test(s)) return { end: addDays(t, 28), open: true };
    if (/\b(today|tonight|today only)\b/.test(s)) return { end: t };
    if (/\btomorrow\b/.test(s)) return { end: addDays(t, 1) };
    if (/\b(end of (the )?month|month end|all month|this month)\b/.test(s)) return { end: new Date(t.getFullYear(), t.getMonth() + 1, 0, 12) };
    if (/\b(end of (the )?week|this weekend|weekend)\b/.test(s)) return { end: nextDow(0), weekend: /weekend/.test(s) };
    if (/\bnext week\b/.test(s)) return { end: addDays(nextDow(0), 7) };
    const inN = s.match(/\b(?:in|for)\s+(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten)\s+(day|week|month)s?\b/);
    if (inN) { const n = NUM[inN[1]] || +inN[1]; return { end: inN[2] === "day" ? addDays(t, n) : inN[2] === "week" ? addDays(t, 7 * n) : new Date(t.getFullYear(), t.getMonth() + n, t.getDate(), 12) }; }
    const md = s.match(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?/);
    if (md) { let d = new Date(+(md[3] || t.getFullYear()), MONTHS.indexOf(md[1].slice(0, 3)), +md[2], 12); if (!md[3] && d < t) d.setFullYear(d.getFullYear() + 1); return { end: d }; }
    const num = s.match(/\b(\d{1,2})\/(\d{1,2})(?:\/(\d{2,4}))?\b/);
    if (num) { let y = num[3] ? (+num[3] < 100 ? 2000 + +num[3] : +num[3]) : t.getFullYear(); let d = new Date(y, +num[1] - 1, +num[2], 12); if (!num[3] && d < t) d.setFullYear(y + 1); return { end: d }; }
    const dow = s.match(/\b(next\s+)?(sunday|monday|tuesday|wednesday|thursday|friday|saturday)\b/);
    if (dow) { let d = nextDow(FULL.indexOf(dow[2])); if (dow[1] && d - t < 864e5) d = addDays(d, 7); return { end: d }; }
    return null;
  }

  function finePrintIn(said) {
    const s = said.toLowerCase(), bits = [];
    const limit = s.match(/limit(?:ed to)?\s+(\w+)(?:\s+per\s+(customer|person))?/);
    if (limit) bits.push(`Limit ${limit[1]} per ${limit[2] || "customer"}`);
    if (/while supplies last/.test(s)) bits.push("While supplies last");
    if (/21\s*\+|21 and (over|up)/.test(s)) bits.push("21+ with valid ID");
    return bits.join(". ");
  }

  // The DispoHype categories, and words that point to each.
  const CATS = [["Flower", /\b(flower|eighths?|ounces?|oz|buds?|smalls|shake)\b/], ["Concentrates", /\b(concentrates?|wax|dabs?|shatter|rosin|resin|badder|budder|diamonds|live resin)\b/],
    ["Pre-rolls", /\b(pre-?rolls?|joints?|blunts?)\b/], ["In-store deal", /\b(in[- ]?store|walk[- ]?ins?|at the counter)\b/],
    ["Online deal", /\b(online|order ahead|pre-?order|website|app only|pickup orders?|delivery)\b/],
    ["Raffles", /\b(raffles?|drawings?|sweepstakes|giveaways?|prize)\b/], ["Gift card", /\bgift ?cards?\b/]];
  const catsIn = text => CATS.filter(([, re]) => re.test(text.toLowerCase())).map(([c]) => c);
  const listing = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];

  function flagsIn(text) {
    const s = text.toLowerCase(), f = [];
    if (/anxiety|sleep|pain|cure|heal|medical|insomnia|depress/.test(s)) f.push("Health claim: say what the product is, not what it treats.");
    if (/free (pre-?roll|joint|gram|eighth|edible|cart|weed|flower)/.test(s)) f.push("Free cannabis giveaways are restricted in many states. A discount or free merch is safer.");
    if (/wrecked|blazed|faded|till you drop|get high/.test(s)) f.push("Wording that encourages overconsumption: keep it factual.");
    return f;
  }

  // The first thing they say: the deal itself, plus anything else they mentioned.
  function newPost(said) {
    const s = said.toLowerCase();
    const isEvent = /pop[- ]?up|event|party|vendor day|class|meet and greet|meet & greet|happy hour|tasting/.test(s);
    const pct = s.match(/(\d{1,2})\s*(%|percent)/), price = s.match(/\$\s?(\d+)|(\d+)\s*dollars?/);
    const bogo = /bogo|buy one,? get one/.test(s);
    const offer = pct ? `${pct[1]}% off` : bogo ? "BOGO" : price ? `$${price[1] || price[2]}` : "";
    const after = said.match(/(?:bogo|buy one,? get one(?: free)?|\d{1,2}\s*(?:%|percent)(?: off)?|\$\s?\d+(?: off)?)\s+(?:on\s+)?(?:all\s+)?(?:of\s+)?(?:our\s+)?([A-Za-z0-9' -]{3,40}?)(?:\s+(?:this|today|tomorrow|every|on|from|until|till|through|thru|limit|while|at|in-store|in store|ends?|expires?)\b|[,.]|$)/i);
    const on = said.match(/\b(?:on|for|off)\s+(?:all\s+)?(?:of\s+)?(?:our\s+)?([A-Za-z0-9' ]{3,40}?)(?:\s+(?:this|today|tomorrow|every|on|from|until|through|till|limit|while|at|in-store|in store)\b|[,.]|$)/i);
    const evName = isEvent ? said.split(/\s+(?:this|today|tomorrow|on|at|from|next|every|sunday|monday|tuesday|wednesday|thursday|friday|saturday|\d)\b/i)[0]
      .replace(/^(we're having|we are having|we have|there's|there is|we got|post)\s+(an?\s+)?/i, "").trim() : "";
    if (!isEvent && !offer && !on) return null;              // nothing that reads as a deal yet
    const thing = on ? on[1].trim() : after ? after[1].trim() : "";
    const what = isEvent ? (evName ? titleCase(evName) : "Pop-Up Event") : thing ? titleCase(thing) : "Special";
    const first = thing.split(" ")[0].toLowerCase();
    const GENERIC = /^(pods?|edibles?|gumm\w*|flower|eighths?|ounces?|carts?|cartridges?|vapes?|pre-?rolls?|concentrates?|wax|dabs?|everything|storewide|items?|products?|the|all|any|select|tinctures?|topicals?|drinks?|beverages?|accessories|glass)$/;
    let start = today(), end = today(), repeat = [], told = false;
    const every = s.match(/every\s+(sun|mon|tue|wed|thu|fri|sat)/);
    if (every) { const i = DAYS.findIndex(d => d.toLowerCase() === every[1]); start = nextDow(i); end = addDays(start, 21); repeat = [DAYS[i]]; told = true; }
    else if (/\bweekend\b/.test(s)) { start = nextDow(6); end = addDays(start, 1); told = true; }
    else {
      const until = s.match(/\b(?:until|till|through|thru|ends?|expires?|good through)\b(.*)/);
      const p = parseEnd(until ? until[1] : s);
      if (p) { end = p.end; told = true; }
      const dayOnly = !until && s.match(/\b(?:on\s+)?(sunday|monday|tuesday|wednesday|thursday|friday|saturday)\b/);
      if (dayOnly) start = end;                               // "Cookies pop-up Saturday": one day
    }
    const tm = s.match(/(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|-|until|till)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/);
    const hh = (h, m, ap) => { h = +h; if ((ap || "pm") === "pm" && h < 12) h += 12; return `${String(h).padStart(2, "0")}:${m || "00"}`; };
    const fine = finePrintIn(said);
    const post = {
      kind: isEvent ? "event" : "deal",
      title: (offer && !isEvent ? `${offer} ${what}` : what).slice(0, 60),
      description: "", brand: thing && !isEvent && !GENERIC.test(first) ? titleCase(first) : "",
      discount: offer, start_date: iso(start), end_date: iso(end < start ? start : end), repeat_days: repeat,
      start_time: tm ? hh(tm[1], tm[2], tm[3] || tm[6]) : "", end_time: tm ? hh(tm[4], tm[5], tm[6]) : "",
      categories: catsIn(said), fine_print: fine, compliance_flags: flagsIn(said),
    };
    return { post, told: { end: told, fine: !!fine } };
  }

  // What the agent remembers about the post it's building (the real agent reads the conversation).
  let conv = { asking: "", told: {}, skipped: {} };
  const reset = () => { conv = { asking: "", told: {}, skipped: {} }; };

  function nextQuestion(p) {
    const ev = p.kind === "event";
    if (!conv.told.cats && !conv.skipped.categories) {
      const has = p.categories || [];
      return ["categories", has.length ? `I put it under ${listing(has)}. Any other categories? Tap them, or say them, then say done.`
        : "What categories is it? Flower, concentrates, pre-rolls, in-store deal, online deal, raffles or gift card. Tap or say as many as fit."];
    }
    if (!p.description && !conv.skipped.description) return ["description", ev ? "Tell me a bit about the event for shoppers." : "Give me a short description shoppers will see."];
    if (!p.fine_print && !conv.skipped.fine_print && !conv.told.fine)
      return ["fine_print", ev ? "Anything shoppers should know, like 21 and up or RSVP? Say none if not." : "Any fine print? Like while supplies last, or a limit per customer. Say none if there isn't any."];
    if (!conv.told.end && p.end_date === p.start_date && !p.repeat_days.length) return ["end_date", ev ? "When does it end?" : "When does the deal expire?"];
    return ["", ""];
  }

  function wrapUp(p) {
    const ev = p.kind === "event";
    const when = p.start_date === p.end_date ? (ev ? `on ${fmt(p.start_date)}` : `today only, ${fmt(p.end_date)}`) : `${ev ? "until" : "expires"} ${fmt(p.end_date)}`;
    const fine = p.fine_print ? ` ${sentence(p.fine_print)}` : "";
    const flag = (p.compliance_flags || []).length ? " Heads up: I flagged some wording, so DispoHype will review it before it goes live." : "";
    return `All set: ${p.title}, ${when}.${fine}${flag} Add a feature image if you like, check the card, then say yes or tap Post.`;
  }

  function addFlags(p, text) { for (const f of flagsIn(text)) if (!p.compliance_flags.includes(f)) p.compliance_flags.push(f); }

  function talk(body) {
    const said = String(body.said || "").trim();
    const posts = (body.posts || []).map(p => ({ ...p, compliance_flags: [...(p.compliance_flags || [])], repeat_days: [...(p.repeat_days || [])], categories: [...(p.categories || [])] }));
    const out = (say, asking = "") => { conv.asking = asking; return { action: "draft", asking, say, posts }; };
    if (!posts.length && conv.asking !== "deal") reset();

    if (posts.length && YES.test(said)) {
      const results = posts.map(p => ({ title: p.title, posted: true, id: "demo", review: !!(p.compliance_flags || []).length }));
      reset();
      return { action: "publish", asking: "", say: "Done. In the real app it's now live on DispoHype.", posts, published: { ok: true, results } };
    }
    if (/^(cancel|scrap|start over|never ?mind|delete (it|that))\b/i.test(said)) { reset(); return { action: "cancel", asking: "", say: "Okay, scrapped. Tap the mic when you've got the next one.", posts: [] }; }

    const p = posts[posts.length - 1];
    // Quick changes at any time
    const pct = said.match(/\bmake it (\d{1,2})\s*(%|percent)/i);
    if (p && pct) {
      const old = p.discount; p.discount = `${pct[1]}% off`;
      p.title = old && p.title.includes(old) ? p.title.replace(old, p.discount) : `${p.discount} ${p.title}`;
      const [k, q] = nextQuestion(p);
      return out(`Changed it to ${p.discount}. ${q || "Want me to post it?"}`, k);
    }

    // They typed the answer into the lit-up box themselves
    if (p && /^i filled in the .* myself\.?$/i.test(said)) {
      if (conv.asking === "end_date") conv.told.end = true;
      if (conv.asking === "categories") conv.told.cats = true;
      if (conv.asking === "fine_print" && !p.fine_print) conv.skipped.fine_print = true;
      if (conv.asking === "description" && !p.description) conv.skipped.description = true;
      const [k, q] = nextQuestion(p);
      return out(`Thanks. ${q || wrapUp(p)}`, k);
    }

    // An answer to the question we asked
    if (p && conv.asking && conv.asking !== "deal") {
      const skip = SKIP.test(said);
      const clean = said.replace(/^(um+|uh+|so|ok(ay)?|yeah|well)[,\s]+/i, "");
      if (conv.asking === "categories") {
        const found = catsIn(said);
        if (/^(done|that'?s (it|all)|all set|next|no more|nope|none|no)\b/i.test(said) || /^done with categories/i.test(said)) {
          conv.told.cats = true; const [k, q] = nextQuestion(p);
          return out(`${p.categories.length ? `Categories: ${listing(p.categories)}.` : "No categories."} ${q || wrapUp(p)}`, k);
        }
        if (!found.length) return out("Sorry, pick from: flower, concentrates, pre-rolls, in-store deal, online deal, raffles or gift card. Or say done.", "categories");
        p.categories = CATS.map(([c]) => c).filter(c => found.includes(c) || p.categories.includes(c));
        conv.told.cats = true; const [k, q] = nextQuestion(p);
        return out(`Got it: ${listing(p.categories)}. ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "description") {
        if (skip) conv.skipped.description = true;
        else { p.description = sentence(clean.replace(/^(the )?description( is|:)?\s*/i, "").replace(/^(it'?s|it is)\s+/i, "")).slice(0, 400); addFlags(p, said); }
        const [k, q] = nextQuestion(p);
        return out(`${skip ? "No description, that's fine." : "Got it."} ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "fine_print") {
        if (skip) conv.skipped.fine_print = true;
        else { p.fine_print = sentence(clean.replace(/^(the )?fine print( is|:)?\s*/i, "").replace(/\b21 and (up|over|older)\b/i, "21+")).replace(/\.$/, "").slice(0, 300); addFlags(p, said); }
        const [k, q] = nextQuestion(p);
        return out(`${skip ? "No fine print." : "Added."} ${q || wrapUp(p)}`, k);
      }
      if (conv.asking === "end_date") {
        const r = parseEnd(said);
        if (!r) return out("Sorry, I didn't catch a date. When does it expire? For example: Sunday, the end of the month, or December 31st.", "end_date");
        if (r.end < new Date(p.start_date + "T00:00")) return out("That's before it starts. When does it expire?", "end_date");
        p.end_date = iso(r.end); conv.told.end = true;
        const [k, q] = nextQuestion(p);
        const note = r.open ? " No end date, so I set it to four weeks; change it on the card if you like." : "";
        return out(q ? `${p.kind === "event" ? "Ends" : "Expires"} ${fmt(p.end_date)}.${note} ${q}` : `${note.trim()} ${wrapUp(p)}`.trim(), k);
      }
    }

    // A new deal or event
    const made = newPost(said);
    if (!made) {
      if (p) { const [k, q] = nextQuestion(p); return out(`Sorry, I didn't follow that. ${q || "Want me to post it, or change something?"}`, k); }
      return out("What's the deal? For example: 20% off all Stiiizy pods.", "deal");
    }
    reset(); conv.told = made.told;
    posts.push(made.post);
    const [k, q] = nextQuestion(made.post);
    return out(`Got it: ${made.post.title}. ${q || wrapUp(made.post)}`, k);
  }

  window.fetch = async (url, opts = {}) => {
    await new Promise(r => setTimeout(r, 500));
    const body = opts.body && typeof opts.body === "string" ? JSON.parse(opts.body) : {};
    if (url === "/api/me") return json({ store: "Happy Dispensary (demo)", server_listening: false, connected: true });
    if (url === "/api/talk") return json(talk(body));
    if (url === "/api/publish") {
      reset();
      return json({ ok: true, results: (body.posts || []).map(p => ({ title: p.title, posted: true, id: "demo", review: !!(p.compliance_flags || []).length })) });
    }
    return json({ detail: "Not in the demo." }, 404);
  };
})();
