
// =================================================================================
// Page UI
// =================================================================================
const TYPES = ["webinar", "course", "sales"];
if (TYPES.includes(location.hash.slice(1))) type = location.hash.slice(1);
const unit = () => type === "course" ? "lesson" : "slide";
const Unit = () => type === "course" ? "Lesson" : "Slide";
const sentences = t => (t || "").split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean);
const hasCheckout = () => /^https:\/\//.test(bot.checkout || "");
const esc = s => String(s);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------- transcript ---------------------------------------------------------
let lastBotTurn = null, lastBotSpan = null, noMic = false;   // noMic: no voice input here (see dictation below)
function log(role, text, turn) {
  $("logEmpty").hidden = true;
  if (role === "bot" && turn != null && turn === lastBotTurn && lastBotSpan) { lastBotSpan.textContent += " " + text; $("paneT").scrollTop = 1e9; return; }
  const d = el("div", "msg " + role);
  if (role !== "tool") d.append(el("b", "", role === "me" ? "You" : bot.name));
  const s = el("span", "", text); d.append(s);
  $("log").append(d); $("paneT").scrollTop = 1e9;
  if (role === "bot") { lastBotTurn = turn; lastBotSpan = s; } else lastBotTurn = null;
}

// ---------- saved transcripts (sites that offer them, e.g. Netlify) ------------
// One id per session (a new one each time the visitor starts); the id begins with the time,
// so the owner's list sorts by date. Only questions, answers and progress are sent.
const SAVE = !!(SRV && !OWNER && !PREVIEW && SRV.features && SRV.features.transcripts);
let sid = null;
const newSid = () => (sid = Date.now().toString(36).padStart(9, "0") + "-" + Math.random().toString(36).slice(2, 10));
function saveTurn(q, a, by, lesson) {
  if (!SAVE || !sid || !a) return;
  api(`/api/bots/${SRV.slug}/turn`, { method: "POST", body: { sid, q: q.slice(0, 500), a: a.slice(0, 2000), by, lesson } }).catch(() => {});
}

// ---------- analytics (this browser) --------------------------------------------
const STATS_KEY = `${KEY}-stats`;
let stats = {};
try { stats = JSON.parse(localStorage.getItem(STATS_KEY) || "{}"); } catch {}
const st = () => (stats[type] ||= { sessions: 0, reached: [], offer: 0, clicks: 0, leads: 0, completed: 0, questions: [] });
let sessReached = new Set(), sessOffer = false;
function track(ev, v) {
  const s = st();
  if (ev === "start") { newSid(); s.sessions++; sessReached = new Set(); sessOffer = false; }
  if (ev === "slide" && !sessReached.has(v)) { sessReached.add(v); s.reached[v] = (s.reached[v] || 0) + 1; }
  if (ev === "offer" && !sessOffer) { sessOffer = true; s.offer++; }
  if (ev === "click") s.clicks++;
  if (ev === "lead") s.leads++;
  if (ev === "complete") s.completed++;
  if (ev === "question") { s.questions.push(v); s.questions = s.questions.slice(-40); }
  if (ev === "scripted") s.scripted = (s.scripted || 0) + 1;
  if (ev === "ai") s.ai = (s.ai || 0) + 1;
  try { localStorage.setItem(STATS_KEY, JSON.stringify(stats)); } catch {}
  if (SRV && !OWNER) { try { navigator.sendBeacon(`/api/bots/${SRV.slug}/event`, new Blob([JSON.stringify({ ev, v: ev === "question" ? String(v).slice(0, 300) : v ?? null, type, sid })], { type: "application/json" })); } catch {} }
  if (!$("hostDrawer").hidden) renderStats();
}
function renderStats() {
  const s = st(), box = $("statsBox"); box.textContent = "";
  const kp = el("div", "kpis");
  const pct = (a, b) => b ? Math.round(a / b * 100) + "%" : "–";
  for (const [v, l] of [[s.sessions, "Sessions"], [pct(s.clicks, s.sessions), "Clicked offer"], [s.leads, "Emails"]]) { const k = el("div", "kpi"); k.append(el("b", "", String(v)), el("span", "", l)); kp.append(k); }
  box.append(kp);
  const f = el("div", "funnel"), max = Math.max(1, s.sessions);
  const rows = [["Started", s.sessions]];
  if (type !== "sales") bot.steps.forEach((x, i) => rows.push([`${Unit()} ${i + 1}`, s.reached[i] || 0]));
  rows.push(["Saw offer", s.offer], ["Clicked join", s.clicks]);
  for (const [l, n] of rows) { const r = el("div"); const bar = el("span"); const i = el("i"); i.style.width = `${n / max * 100}%`; bar.append(i); r.append(el("span", "", l), bar, el("span", "", String(n))); f.append(r); }
  box.append(f);
  if (s.scripted || s.ai) {
    const n = (s.scripted || 0) + (s.ai || 0);
    box.append(el("p", "diag", `Answers from your script and FAQ: ${s.scripted || 0} of ${n} (no AI cost). Answers by Claude: ${s.ai || 0}.`));
  }
  if (s.questions.length) {
    box.append(el("p", "diag", "Latest questions"));
    const q = el("ol", "qs"); s.questions.slice(-6).reverse().forEach(x => q.append(el("li", "", x))); box.append(q);
  }
  if (!s.sessions) box.append(el("p", "diag", "No sessions yet. Run the page and the drop-off per slide shows up here."));
}

// ---------- brand ------------------------------------------------------------------
function initials() { return (bot.logo || bot.business.split(/\s+/).map(w => w[0]).join("").slice(0, 2) || "A").toUpperCase(); }
function scheme() { return SCHEMES.find(x => x.id === bot.theme) || SCHEMES[0]; }
function applyBrand() {
  const sc = scheme();
  document.documentElement.dataset.scheme = sc.id;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", sc.bg);
  const a = /^#[0-9a-f]{6}$/i.test(bot.accent || "") ? bot.accent : sc.accent;     // no accent of their own: the scheme's
  document.documentElement.style.setProperty("--accent", a);
  const [r, g, b] = [1, 3, 5].map(i => parseInt(a.slice(i, i + 2), 16));
  document.documentElement.style.setProperty("--accent-ink", (r * 299 + g * 587 + b * 114) / 1000 > 150 ? "#0b0f1f" : "#ffffff");
  $("logo").textContent = initials(); $("brandName").textContent = bot.business;
  $("accent").value = a; $("logoTxt").value = initials(); $("scheme").value = sc.id;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" fill="${a}"/><text x="32" y="42" font-family="Arial" font-weight="700" font-size="26" text-anchor="middle" fill="#fff">${initials().replace(/[<&]/g, "")}</text></svg>`;
  $("favicon").href = "data:image/svg+xml," + encodeURIComponent(svg);
}

// ---------- progress / lessons ------------------------------------------------------
const PROG_KEY = () => `${KEY}-progress-${type}`;
function savedSlide() { try { return +localStorage.getItem(PROG_KEY()) || 0; } catch { return 0; } }
const DONE_KEY = `${KEY}-done`;
let doneSet = new Set();
try { doneSet = new Set(JSON.parse(localStorage.getItem(DONE_KEY) || "[]")); } catch {}
function saveDone() { try { localStorage.setItem(DONE_KEY, JSON.stringify([...doneSet])); } catch {} }
let resumeAt = 0, curSlide = 0, picked = false, revealed = null;

// ---------- slides -----------------------------------------------------------------
function parseLayout(t) { const m = t.match(/^\s*\[(points|cards|statement|quiz)\]\s*/i); return m ? [m[1].toLowerCase(), t.slice(m[0].length)] : [null, t]; }
function slideTitle(i) { return parseLayout(bot.steps[i].title)[1]; }
// ---------- quiz -------------------------------------------------------------------
// A "[quiz]" lesson's body is the question, then each choice as its own sentence, with "*"
// before the right one: "What part absorbs water? Flowers. *Roots. Leaves." Answered on the
// page by tap, voice or typing, with no AI call.
const LETTERS = "ABCDEF";
function quizOf(i) {
  const s = bot.steps[i]; if (!s || parseLayout(s.title)[0] !== "quiz") return null;
  const parts = sentences(s.body), q = parts.findIndex(x => x.endsWith("?"));
  if (q < 0) return null;
  const opts = parts.slice(q + 1).map(x => x.replace(/\.$/, "").trim()).filter(Boolean).slice(0, 6);
  const ans = opts.findIndex(x => x.startsWith("*"));
  if (opts.length < 2 || ans < 0 || opts.filter(x => x.startsWith("*")).length > 1) return null;
  return { q: parts.slice(0, q + 1).join(" "), opts: opts.map(x => x.replace(/^\*\s*/, "")), ans };
}
let quizAns = new Map();                    // lesson -> was the answer right
const quizTotal = () => bot.steps.filter((_, i) => quizOf(i)).length;
const quizScore = () => [...quizAns.values()].filter(Boolean).length;
const QUIZ_FILLER = new Set("i think it s is its the answer my option letter maybe guess say go with im going to pick choose final um uh ok okay so that would i ll".split(" "));
const SAY_LETTER = { a: 0, ay: 0, eh: 0, hey: 0, b: 1, be: 1, bee: 1, c: 2, see: 2, sea: 2, she: 2, d: 3, dee: 3, e: 4, f: 5, ef: 5 };
const norm = t => t.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\b(the|a|an|its|it's|i think|answer|is|option|letter)\b/g, " ").replace(/\s+/g, " ").trim();
// What the learner chose, from what they said or typed; -1 if it isn't an answer.
function quizPick(Q, text) {
  const raw = text.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\bi d\b/g, " ").trim(), w = raw.split(/\s+/);
  // "B", "bee", "is it B?", "I'd say C", "my answer is option A": filler words around a single letter.
  const core = w.filter(x => !QUIZ_FILLER.has(x));
  if (core.length === 1 && w.length <= 7 && SAY_LETTER[core[0]] !== undefined && SAY_LETTER[core[0]] < Q.opts.length) return SAY_LETTER[core[0]];
  const t = norm(text); if (!t || w.length > 12) return -1;
  const hits = Q.opts.map((o, j) => [j, norm(o)]).filter(([, o]) => o && (t.includes(o) || (t.length >= 3 && o.split(" ").includes(t))));
  return hits.length === 1 ? hits[0][0] : -1;
}
function quizLines(i) {
  const Q = quizOf(i);
  return `${Q.q} ${Q.opts.map((o, j) => `Option ${LETTERS[j]}: ${o}.`).join(" ")} Tap or say your answer.`;
}
const PRAISE = ["That's right!", "Correct, nice work!", "Yes, exactly right!"];
function answerQuiz(i, j, logged = false) {
  const Q = quizOf(i); if (!Q || quizAns.has(i) || !started) return;
  const right = j === Q.ans; quizAns.set(i, right);
  $("slideCard").querySelectorAll(".opt").forEach((b, k) => { b.disabled = true; b.classList.toggle("right", k === Q.ans); b.classList.toggle("wrong", k === j && !right); });
  const fb = right ? `${PRAISE[quizAns.size % PRAISE.length]} The answer is ${LETTERS[Q.ans]}, ${Q.opts[Q.ans]}.` : `Not quite. The answer is ${LETTERS[Q.ans]}, ${Q.opts[Q.ans]}.`;
  if (!logged) log("me", `${LETTERS[j]}: ${Q.opts[j]}`);
  saveTurn(`Quiz: ${Q.q} Picked ${LETTERS[j]}: ${Q.opts[j]}`, fb, "quiz", i);
  handle("(quiz)", { internal: true, quiz: fb });
}
function renderSlide(i) {
  const s = bot.steps[i], n = bot.steps.length;
  let [lay, title] = parseLayout(s.title);
  const pts = sentences(s.body).map(x => x.replace(/\.$/, ""));
  lay ||= ["points", "cards", "statement", "points"][i % 4];
  const Q = lay === "quiz" ? quizOf(i) : null;
  if (lay === "quiz" && !Q) lay = "points";
  if (lay === "cards" && (pts.length < 2 || pts.length > 4)) lay = "points";
  if (lay === "statement" && !pts.length) lay = "points";
  const c = $("slideCard"); c.className = `slide lay-${lay}`; c.textContent = "";
  c.append(el("p", "kicker", `${Unit()} ${i + 1} of ${n}`), el("h2", "", title));
  if (Q) {
    c.append(el("p", "big", Q.q));
    const g = el("div", "opts"), done = quizAns.has(i);
    Q.opts.forEach((o, j) => {
      const b = el("button", "opt item"); b.type = "button"; b.append(el("span", "n", LETTERS[j]), el("span", "", o));
      if (done) { b.disabled = true; b.classList.toggle("right", j === Q.ans); }
      b.onclick = () => answerQuiz(i, j); g.append(b);
    });
    c.append(g);
  } else if (lay === "cards") {
    const g = el("div", "cards");
    pts.forEach((p, j) => { const k = el("div", "card item"); k.append(el("span", "n", String(j + 1)), el("p", "", p)); g.append(k); });
    c.append(g);
  } else if (lay === "statement") {
    c.append(el("p", "big item", pts[0]));
    const u = el("ul"); pts.slice(1).forEach(p => u.append(el("li", "item", p))); c.append(u);
  } else {
    const u = el("ul"); pts.forEach(p => u.append(el("li", "item", p))); c.append(u);
  }
  c.append(el("span", "num", String(i + 1).padStart(2, "0")));
  const f = el("div", "foot"); f.append(el("span", "logo", initials()), el("span", "", bot.business)); c.append(f);
  if (!reduceMotion) { c.classList.remove("enter"); void c.offsetWidth; c.classList.add("enter"); }
  revealed = null;
}
// null = everything shown; k = items 0..k shown, item k highlighted
function setReveal(k) {
  revealed = k;
  $("slideCard").querySelectorAll(".item").forEach((it, j) => {
    it.classList.toggle("future", k !== null && j > k);
    it.classList.toggle("now", k !== null && j === k);
  });
}
function renderChapters() {
  const c = $("chapters"); c.textContent = "";
  bot.steps.forEach((s, i) => {
    const b = el("button"); b.type = "button";
    b.className = i < curSlide ? "done" : i === curSlide ? "cur" : "";
    b.title = `${Unit()} ${i + 1}: ${slideTitle(i)}`; b.setAttribute("aria-label", b.title);
    if (i === curSlide) b.setAttribute("aria-current", "step");
    b.onclick = () => goTo(i);
    c.append(b);
  });
  $("slideNo").textContent = `${curSlide + 1} / ${bot.steps.length}`;
}
function renderLessons() {
  const ol = $("lessons"); ol.textContent = "";
  bot.steps.forEach((s, i) => {
    const li = el("li", doneSet.has(i) ? "done" : ""), b = el("button");
    b.type = "button"; if (i === curSlide) b.setAttribute("aria-current", "true");
    b.append(el("span", "ck", "✓"), el("span", "", `${i + 1}. ${slideTitle(i)}`));
    b.onclick = () => goTo(i);
    li.append(b); ol.append(li);
  });
  const p = bot.steps.length ? Math.round([...doneSet].filter(i => i < bot.steps.length).length / bot.steps.length * 100) : 0;
  $("meter").style.width = p + "%"; $("meterLbl").textContent = `${p}% complete`;
}

const ui = {
  checkout(now = false) {
    if (!hasCheckout()) return;
    if (!now && type !== "sales" && started && (thinking || talking())) { offerPending = true; return; }
    offerPending = false;
    unlockOffer(); showOffer();
    log("tool", "Offer on screen");
  },
  slide(i, preview = false) {
    if (!bot.steps[i]) return;
    curSlide = i;
    renderSlide(i); renderChapters(); renderLessons(); updateControls();
    if (preview) return;
    try { localStorage.setItem(PROG_KEY(), String(i + 1)); } catch {}
    if (type === "webinar") nextSlide = i + 1;
    track("slide", i);
  },
  lead(email, note = "") {
    leadEmail = email;
    if (SRV) api(`/api/bots/${SRV.slug}/lead`, { method: "POST", body: { email, note: String(note).slice(0, 300), sid } }).catch(() => {}); $("emailLbl").textContent = "Email saved"; $("endMail").lastChild.textContent = "Notes on their way"; log("tool", `Email saved: ${email}`); track("lead"); },
  done(i) {
    if (doneSet.has(i)) return;
    doneSet.add(i); saveDone(); renderLessons();
    if (bot.steps.every((_, j) => doneSet.has(j))) { track("complete"); if (started) offerPending = true; else ui.checkout(); }   // shown as she presents the offer
  },
};

// ---------- landing ---------------------------------------------------------------
function minutes() {
  const words = (bot.steps.map(s => s.title + " " + s.body).join(" ") + " " + bot.offer).split(/\s+/).length;
  return Math.max(2, Math.ceil(words / 140 + bot.steps.length * .25));
}
function startLabel() {
  if (type === "sales") return `Talk to ${bot.name}`;
  if (picked) return `Start at ${unit()} ${resumeAt}`;
  if (resumeAt > 0) return type === "webinar" ? "Resume the webinar" : "Resume the course";
  return type === "webinar" ? "Start the webinar" : "Start the course";
}
function renderLanding() {
  const n = bot.steps.length;
  $("title").textContent = bot.title || bot.business;
  $("tagline").textContent = bot.tagline || sentences(bot.about)[0] || "";
  $("eyebrow").textContent = type === "webinar" ? `Interactive training · about ${minutes()} min` : type === "course" ? `Self-paced course · ${n} lessons` : `Questions? Ask ${bot.name}`;
  $("learnWrap").hidden = type === "sales" || !n;
  $("learnH").textContent = type === "course" ? "Lessons" : "What you'll learn";
  const ol = $("learn"); ol.textContent = "";
  bot.steps.forEach((s, i) => {
    const li = el("li"), b = el("button"); b.type = "button";
    b.append(el("span", "n", doneSet.has(i) && type === "course" ? "✓" : String(i + 1)), el("span", "t", slideTitle(i)), el("span", "go", "Start here"));
    b.onclick = () => pickStart(i);
    li.append(b); ol.append(li);
  });
  markPicked();
  $("start").textContent = startLabel();
  $("hostline").textContent = "";
  const b = el("b", "", bot.name);
  $("hostline").append(type === "sales" ? "Get answers from " : "Presented by ", b, `, the AI host for ${bot.business}. Ask questions any time, by voice or text.`);
  const pr = $("proof"); pr.textContent = "";
  for (const t of bot.testimonials || []) {
    const q = el("figure", "quote"); q.style.margin = "0";
    q.append(el("div", "stars", "★★★★★"), el("p", "", `“${t.quote}”`), el("small", "", `— ${t.name}`));
    pr.append(q);
  }
  pr.hidden = !pr.children.length;
}
function markPicked() {
  [...$("learn").querySelectorAll("button")].forEach((b, i) => b.setAttribute("aria-current", String(resumeAt > 0 && i === resumeAt - 1)));
}
function pickStart(i) {
  resumeAt = i + 1; picked = i > 0;
  if (!picked && !savedSlide()) resumeAt = 0;
  $("resumeNote").hidden = !picked;
  $("resumeNote").textContent = picked ? `You'll start at ${unit()} ${i + 1}.` : "";
  $("start").textContent = startLabel(); markPicked();
  if (started) goTo(i);
}

// ---------- the presenter moves between screens -------------------------------------
function moveFace(slot) { $(slot).append($("face")); }
function show(screen) {
  for (const s of ["landing", "stage", "ended"]) $(s).hidden = s !== screen;
  moveFace({ landing: "faceLanding", stage: "faceStage", ended: "faceEnded" }[screen]);
  $("facePlay").hidden = screen !== "landing";
  $("livePill").hidden = screen !== "stage";
  window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
}

// ---------- suggestion chips ------------------------------------------------------
let asked = new Set();
function chipList() {
  const qs = bot.faq.map(x => x.q);
  if (hasCheckout()) qs.push("What does the program include?");
  return qs.filter(q => !asked.has(q.toLowerCase())).slice(0, type === "sales" ? 4 : 3);
}
function renderChips() {
  const c = $("chips"); c.textContent = "";
  for (const q of chipList()) {
    const b = el("button", "chip", q); b.type = "button";
    b.onclick = () => { $("text").value = ""; handle(q); };
    c.append(b);
  }
  c.hidden = !started || !c.children.length;
}

// ---------- reset to the landing page -------------------------------------------
function resetView() {
  stopSpeaking(); if (abort) abort.abort();
  presenting = false; courseOn = false; presentTok++; clearTimeout(autoTimer); busy++; started = false;
  quizAns = new Map();
  clearCaps();
  offerShown = false; offerUnlocked = false; offerPending = false; $("offer").hidden = true;
  history = []; step = -1; $("log").textContent = ""; $("logEmpty").hidden = false; lastBotTurn = null;
  asked = new Set();
  document.body.classList.toggle("fmt-sales", type === "sales");
  document.title = `${bot.title || bot.business} · ${bot.business}`;
  $("l3name").textContent = bot.name; $("hearLbl").textContent = `Tap to hear ${bot.name}`;
  $("copy").textContent = `© ${new Date().getFullYear()} ${bot.business}`;
  $("disclose").textContent = `${bot.name} is an AI host, not a person.` + (SAVE ? " Conversations are saved for 90 days to improve this course." : "");
  $("saveNote").hidden = !SAVE;
  $("talkHint").textContent = noMic ? "Voice input isn't available here. Type your question, or use the mic on your keyboard." : `Press Space or tap ${bot.name}, then talk. It sends when you pause.`;
  $("text").placeholder = `Ask ${bot.name} anything…`;
  applyBrand();
  resumeAt = type !== "sales" && bot.steps.length ? Math.min(savedSlide(), bot.steps.length) : 0;
  picked = false;
  $("resumeNote").hidden = !resumeAt;
  $("resumeNote").textContent = resumeAt ? `You stopped at ${unit()} ${resumeAt}.` : "";
  for (const id of ["text", "send"]) $(id).disabled = true;
  $("tabs").hidden = type !== "course";
  selectTab("T");
  $("notes").value = (() => { try { return localStorage.getItem(`${KEY}-notes`) || ""; } catch { return ""; } })();
  if (type !== "sales" && bot.steps.length) ui.slide(resumeAt ? resumeAt - 1 : 0, true);
  renderLanding(); renderSales(); renderChips(); updateDock();
  document.querySelectorAll("[data-type]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.type === type)));
  show("landing");
  updateControls(); setStatus();
}
function renderSales() {
  $("spTitle").textContent = offerName();
  $("spLede").textContent = sentences(bot.offer).slice(0, 1).join(" ");
  fillIncl($("spIncl"));
  $("spJoin").textContent = bot.cta || "Join now"; $("spJoin").href = hasCheckout() ? bot.checkout : "#"; $("spJoin").hidden = !hasCheckout();
  $("spGuar").textContent = bot.guarantee ? `🛡  ${bot.guarantee}` : "";
}
function fillIncl(ul) { ul.textContent = ""; (bot.includes || []).forEach(x => ul.append(el("li", "", x))); ul.hidden = !ul.children.length; }

// ---------- one turn of conversation ---------------------------------------------
let started = false, busy = 0, thinking = false;
async function say(text, meta, turn) {
  log("bot", text, turn);
  const parts = sentences(text);              // recordings are per sentence
  if (parts.length > 1 && (parts.every(recordedUrl) || (SRV && SRV.features.tts))) { await Promise.all(parts.map(x => speak(x, meta))); return; }
  await speak(text, meta);
}
const CONTINUE = /^\s*(ok(ay)?[,.]?\s*)?(next|continue|go on|keep going|carry on|resume|go ahead|yes|yeah|sure)\b[\s\S]{0,20}$/i;
async function handle(text, opts = {}) {
  text = text.trim().slice(0, 500); if (!text || !started) return false;
  clearTimeout(autoTimer);
  stopSpeaking(); if (abort) abort.abort();
  if (!opts.internal) {
    log("me", text);
    asked.add(text.toLowerCase()); renderChips();
    if (type === "webinar" && CONTINUE.test(text)) { presenting = true; updateControls(); return present(); }
    { const Q = type === "course" && !quizAns.has(curSlide) ? quizOf(curSlide) : null, j = Q ? quizPick(Q, text) : -1;
      if (j >= 0) { asked.delete(text.toLowerCase()); answerQuiz(curSlide, j, true); return true; } }
    track("question", text);
  }
  const my = ++busy;
  thinking = true;
  const slideTurn = opts.slide !== undefined && opts.slide === curSlide ? opts.slide : null;
  if (slideTurn !== null) setReveal(-1);
  const chain = []; let idx = 0, answer = "", by = "script";
  const qLesson = type === "sales" ? null : curSlide;
  const sayS = s => {
    answer += (answer ? " " : "") + s;
    const j = idx++;
    const item = slideTurn === null ? null : j - 1;      // line 0 is the title
    chain.push(say(s, slideTurn === null ? null : { slide: slideTurn, item }, my));
  };
  try {
    // Lowest cost first: slides, lessons and FAQ answers come from the script (and can be
    // pre-recorded); only other questions go to Claude.
    const script = opts.internal ? offlinePresent(opts) : scriptedReply(text);
    if (script !== null) { for (const s of sentences(script)) sayS(s); if (!opts.internal) track("scripted"); }
    else if (sample) { by = "ai"; track("ai"); await claudeReply(onScreen() + text, s => { if (my === busy) sayS(s); }); }
    else { by = "offline"; for (const s of sentences(offlineReply(text))) sayS(s); }
  } catch (e) {
    thinking = false;
    if (my !== busy || e?.name === "AbortError" || e?.code === "aborted") return false;
    if (e?.code === "not_granted") { sample = null; for (const s of sentences(opts.internal ? offlinePresent(opts) : offlineReply(text))) sayS(s); }
    else chain.push(say(e?.code === "rate_limited" ? "Sorry, I'm a little busy right now. Could you ask again in a moment?" : "Sorry, I lost my train of thought. Could you say that again?", null, my));
  }
  if (my === busy) setStatus();
  if (!opts.internal) saveTurn(text, answer, by, qLesson);
  await Promise.all(chain);
  thinking = false;
  if (my !== busy) return false;
  if (slideTurn !== null && curSlide === slideTurn) setReveal(null);
  if (offerPending) await flushOffer(my);
  if (type === "webinar" && opts.slide !== undefined && opts.slide < bot.steps.length - 1) {
    const q = CHECKINS[opts.slide % CHECKINS.length];
    const last = history[history.length - 1];
    if (last && last.role === "assistant") last.content += " " + q;
    await say(q, null, my);
    if (my !== busy) return false;
    scheduleNext(my, 4500);                 // time to answer before she moves on
  } else if (type === "course" && !opts.last) scheduleCourse(my, opts.slide !== undefined ? opts.slide : curSlide, opts.quiz ? 2500 : 6000);
  else scheduleNext(my);
  scheduleWrap();
  return true;
}
// Asking what the product costs ("how much is it?"), not how to price something.
const PRICE_Q = /\bhow much (is|does|do|will|for|would)\b|\bwhat('?s| is| does| would)\b.{0,25}\b(price|cost)\b|\b(price|cost) of (it|this|that|the \w+)\b|\bis it (expensive|pricey)\b|\bany (extra |hidden )?fees\b/;
// Turns the page answers by itself, with no AI call.
function scriptedReply(t) {
  const f = faqMatch(t); if (f) return f.a;
  const l = t.toLowerCase().trim(), words = l.split(/\s+/).length, q = /\?/.test(t);
  if (/[\w.+-]+@[\w-]+\.[\w.-]+/.test(t)) return offlineReply(t);
  if (words <= 8 && !q && /\b(buy|purchase|checkout|check out|sign me up|sign up|enrol|enroll|pay)\b/.test(l)) return offlineReply(t);
  // "How much is it?" gets the owner's own offer text: free, and the offer pops up as she says the price.
  if (bot.offer && words <= 12 && PRICE_Q.test(l) && !/\b(time|hours?|long|weeks?|minutes?)\b/.test(l)) return bot.offer;
  if (type === "course" && words <= 6 && !q && /^(ok(ay)?|yes|yeah|yep|sure|got it|that makes sense|makes sense|next|continue|ready|understood|i understand|go on)\b/.test(l)) return offlineReply(t);
  return null;
}
// Tells Claude what the visitor is looking at, since it no longer narrates the slides.
function onScreen() {
  return type !== "sales" && bot.steps[curSlide] ? `(On screen: ${Unit().toLowerCase()} ${curSlide + 1}, "${slideTitle(curSlide)}".) ` : "";
}
// Every line the page can say without Claude: the list to pre-record once.
function scriptLines() {
  const out = new Set(), add = t => sentences(t).forEach(x => out.add(recKey(x)));
  const keep = { resumeAt, picked };
  for (const [r, p] of [[0, false], [2, false], [2, true]]) { resumeAt = r; picked = p; add(greeting()); }
  resumeAt = keep.resumeAt; picked = keep.picked;
  bot.steps.forEach((_, i) => add(offlinePresent({ slide: i })));
  if (type === "webinar") { CHECKINS.forEach(add); add(`That's the end of the webinar. ${bot.offer} Any questions?`); }
  if (type === "course") add(`That's everything. ${bot.offer} Any questions?`);
  bot.faq.forEach(x => add(x.a));
  add("Great. I've put the checkout button on your screen. Any questions before you go ahead?");
  add("Thanks, I've noted your email so the team can follow up.");
  return [...out].filter(Boolean);
}
const CHECKINS = ["Any questions so far? If not, I'll keep going.", "Did that make sense? Jump in anytime.", "Ready for the next one?"];

// ---------- webinar: keeps presenting on its own ---------------------------------
let presenting = false, nextSlide = 0, micOn = false, autoTimer = null;
function scheduleNext(my, wait = 900) {
  clearTimeout(autoTimer);
  if (type !== "webinar" || !presenting || !started) return;
  autoTimer = setTimeout(function go() {
    if (my !== busy || !presenting) return;
    if (micOn || $("text").value.trim()) { autoTimer = setTimeout(go, 1000); return; }   // they're answering
    present();
  }, wait);
}
// ---------- course: moves on by itself when the learner says nothing ---------------------
// After each lesson she checks in; if they don't answer within a few seconds she marks the
// lesson done and teaches the next one. Talking, typing or pausing holds her.
let courseOn = false;
function scheduleCourse(my, k, wait = 6000) {
  clearTimeout(autoTimer);
  if (type !== "course" || !courseOn || !started || step >= bot.steps.length) return;
  if (quizOf(k) && !quizAns.has(k)) return;                   // a quiz question waits for an answer
  autoTimer = setTimeout(function go() {
    if (my !== busy || !courseOn || !started) return;
    if (micOn || $("text").value.trim()) { autoTimer = setTimeout(go, 1000); return; }   // they're answering
    nextLesson(k);
  }, wait);
}
async function nextLesson(k) {
  const n = bot.steps.length, T = Object.fromEntries(tools().map(x => [x.name, x]));
  if (T.mark_lesson_complete) T.mark_lesson_complete.execute({ lesson: k });
  if (k + 1 >= n) {
    step = n; courseOn = false; updateControls();
    const ok = await handle("(Page note: that was the last lesson. Wrap up and present the offer.)", { internal: true, last: true });
    if (ok && started) { if (!offerShown) offerPending = true; await flushOffer(busy); scheduleWrap(); }
    return;
  }
  ui.slide(k + 1); step = k + 1;
  handle(`(Page note: lesson ${k + 2} of ${n}, "${slideTitle(k + 1)}", is now on screen. Teach it briefly, then check they understood.)`, { internal: true, slide: k + 1 });
}
// After the last lesson (or slide) she waits for questions; if none come, the session ends by itself
// and the end screen shows what's next. Talking, typing or a pending answer holds it.
const WRAP_MS = 15000;
let wrapTimer = null;
function scheduleWrap() {
  clearTimeout(wrapTimer);
  const done = type === "course" ? step >= bot.steps.length : type === "webinar" ? !presenting && nextSlide >= bot.steps.length : false;
  if (!started || !done) return;
  wrapTimer = setTimeout(function go() {
    if (!started) return;
    if (micOn || thinking || talking() || $("text").value.trim() || document.activeElement === $("text")) { wrapTimer = setTimeout(go, 3000); return; }
    endSession();
  }, WRAP_MS);
}
let presentTok = 0;
async function present() {
  const n = bot.steps.length, k = nextSlide, tok = ++presentTok;
  if (k >= n) {
    presenting = false; updateControls();
    const ok = await handle("(Page note: that was the last slide. Wrap up in two or three sentences, present the offer, and use show_checkout_link. Then invite questions.)", { internal: true, last: true });
    if (ok && tok === presentTok && started) { if (!offerShown) offerPending = true; await flushOffer(busy); scheduleWrap(); }
    return ok;
  }
  ui.slide(k);
  const ok = await handle(`(Page note: slide ${k + 1} of ${n}, "${slideTitle(k)}", is now on screen. Present it.)`, { internal: true, slide: k });
  if (!ok && tok === presentTok && nextSlide === k + 1) nextSlide = k;   // cut off mid-slide: present it again when we resume
  updateControls();
  return ok;
}
function offlinePresent(o) {
  if (o.quiz) return o.quiz;
  if (o.last) { const T = Object.fromEntries(tools().map(x => [x.name, x])); if (T.show_checkout_link) T.show_checkout_link.execute({}); return type === "course" ? `That's everything.${quizAns.size ? ` You scored ${quizScore()} out of ${quizTotal()} on the quiz.` : ""} ${bot.offer} Any questions?` : `That's the end of the webinar. ${bot.offer} Any questions?`; }
  if (quizOf(o.slide)) return quizLines(o.slide);
  if (o.play) return `${slideTitle(o.slide)}. ${bot.steps[o.slide].body}`;
  const s = bot.steps[o.slide];
  return `${slideTitle(o.slide)}. ${s.body}${type === "course" ? " Does that make sense? Ask me anything, or I'll keep going." : ""}`;
}

// ---------- offer -------------------------------------------------------------------
let offerShown = false, offerUnlocked = false, offerPending = false;
// Is she still saying something? (a line is playing and hasn't reached its end)
function talking() {
  if (speakingNow) return true;
  return !!(current && !current.done && lineU(current, performance.now()) < current.vis.units + 3);
}
// Resolves once she has been quiet for a moment (gives up after 90 s).
function waitQuiet(ms = 700) {
  return new Promise(res => {
    const t0 = performance.now(); let quietSince = 0;
    (function tick() {
      const now = performance.now();
      if (talking() || thinking) quietSince = 0; else if (!quietSince) quietSince = now;
      if ((quietSince && now - quietSince >= ms) || now - t0 > 90000) return res();
      setTimeout(tick, 120);
    })();
  });
}
// Is this line about the offer or its price? Then the offer pops up as she starts saying it.
function mentionsOffer(t) {
  const k = recKey(t).toLowerCase();
  if (sentences(bot.offer).some(s => recKey(s).toLowerCase() === k)) return true;
  const num = price().replace(/[^\d.]/g, "").replace(/\.$/, "");
  if (num && new RegExp(`\\$\\s?${num.replace(".", "\\.")}\\b|\\b${num.replace(".", "\\.")}\\s*(dollars|bucks|usd)\\b`, "i").test(t)) return true;
  return /\b(costs?|price[ds]?|pricing|investment)\b/i.test(t) && /\$\s?\d|\b\d[\d,.]*\s*(dollars|usd)\b/i.test(t);
}
let offerLine = null;
function offerOnCue() {           // called every frame: once per line, as it starts playing
  if (!current || current.done || current === offerLine) return;
  offerLine = current;
  if (!started || offerShown || !hasCheckout()) return;
  if ((type === "sales" || offerPending || offerUnlocked) && mentionsOffer(current.text)) ui.checkout(true);
}
async function flushOffer(my) {
  if (!offerPending) return;
  await waitQuiet();
  if (offerPending && started && (my === undefined || my === busy) && !thinking) ui.checkout();
}
function offerName() {
  const c = (bot.cta || "").replace(/^\s*(join|get|buy|start|enrol+|enroll)\s+(the\s+)?/i, "").replace(/\s*[–—-]\s*\$.*$/, "").trim();
  return c || bot.title || bot.business;
}
function price() { const m = (bot.cta || "").match(/\$\s?[\d,.]+/) || (bot.offer || "").match(/\$\s?[\d,.]+/); return m ? m[0] : ""; }
function unlockOffer() {
  if (!offerUnlocked) { offerUnlocked = true; track("offer"); }
  updateDock();
}
function showOffer() {
  if (!hasCheckout()) return;
  offerShown = true;
  $("offerTitle").textContent = offerName();
  $("offerSub").textContent = started ? "Tap below to join. The session keeps going." : "Tap below to join. Your spot is still open.";
  fillIncl($("offerIncl"));
  $("offerJoin").href = bot.checkout; $("offerJoin").textContent = `${bot.cta || "Join now"} →`;
  $("offerGuar").textContent = bot.guarantee || ""; $("offerGuar").hidden = !bot.guarantee;
  $("offer").hidden = false;
}
function updateDock() {
  const on = hasCheckout() && (type === "sales" ? started : offerUnlocked);
  $("dock").hidden = !on; document.body.classList.toggle("has-dock", on);
  $("buy").href = hasCheckout() ? bot.checkout : "#"; { const full = bot.cta || "Join now", pr = (full.match(/\$[\d,.]+/) || [""])[0];
    const b = $("buy"); b.textContent = ""; const f = document.createElement("span"), sh = document.createElement("span");
    f.className = "lf"; f.textContent = full; sh.className = "ls"; sh.textContent = pr ? "Join now · " + pr : "Join now";
    b.append(f, sh); b.setAttribute("aria-label", full); }
  $("dockWhat").textContent = offerName(); $("dockSub").textContent = bot.guarantee || price();
}
$("offerClose").onclick = () => { $("offer").hidden = true; };
$("offerMail").onclick = () => openEmail();
// Stripe Payment Links: tag the payment with this session (so the owner sees who paid) and fill in a known email.
let leadEmail = "";
function payUrl() {
  const u = bot.checkout || "";
  if (!/^https:\/\/buy\.stripe\.com\//.test(u)) return u;
  try {
    const x = new URL(u);
    if (SRV && sid) x.searchParams.set("client_reference_id", `${SRV.slug}__${sid}`);
    if (leadEmail) x.searchParams.set("prefilled_email", leadEmail);
    return x.href;
  } catch { return u; }
}
for (const id of ["offerJoin", "buy", "eoJoin", "spJoin"]) $(id).addEventListener("click", e => { if (hasCheckout()) e.currentTarget.href = payUrl(); track("click"); });

// ---------- skip through slides / lessons --------------------------------------------
function goTo(i) {
  const n = bot.steps.length;
  if (!n || type === "sales") return;
  if (!started) { pickStart(Math.max(0, Math.min(i, n - 1))); return; }
  clearTimeout(autoTimer); busy++; stopSpeaking(); if (abort) abort.abort();
  if (type === "webinar") {
    nextSlide = Math.max(0, Math.min(i, n));   // n = past the last slide: wrap up with the offer
    presenting = true; updateControls();
    return present();
  }
  i = Math.max(0, Math.min(i, n - 1));
  ui.slide(i); step = i; courseOn = true;
  handle(`(Page note: the learner opened lesson ${i + 1} of ${n}, "${slideTitle(i)}", which is now on screen. Teach it briefly, then check they understood.)`, { internal: true, slide: i });
}
$("slidePrev").onclick = () => goTo(curSlide - 1);
$("slideNext").onclick = () => goTo(type === "webinar" && !presenting && nextSlide > curSlide && curSlide < bot.steps.length - 1 ? curSlide + 1 : curSlide + 1);

// ---------- player controls -------------------------------------------------------
const ICON = {
  pause: '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>',
  play: '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z"/></svg>',
};
let playState = "";
function isPlaying() { return type === "webinar" ? presenting : !!(speakingNow || (current && !current.done) || thinking || (type === "course" && courseOn && started && step < bot.steps.length)); }
function updateControls() {
  const n = bot.steps.length, web = type === "webinar";
  const over = web && started && nextSlide >= n && !presenting;
  const ps = over ? "over" : isPlaying() ? "pause" : "play";
  if (ps !== playState) {
    playState = ps;
    $("playBtn").innerHTML = ps === "pause" ? ICON.pause : ICON.play;
    $("playBtn").setAttribute("aria-label", ps === "pause" ? (web ? "Pause the webinar (K)" : "Stop talking (K)") : web ? "Continue the webinar (K)" : `Continue the ${unit()} (K)`);
    $("playBtn").title = $("playBtn").getAttribute("aria-label");
  }
  $("playBtn").disabled = !started || over;
  $("slidePrev").disabled = !started || curSlide <= 0;
  $("slideNext").disabled = !started || (web ? nextSlide > n || (over) : curSlide >= n - 1);
  $("slideNext").setAttribute("aria-label", web && curSlide >= n - 1 ? "Finish: go to the offer" : `Next ${unit()}`);
  const endTxt = web ? "End webinar" : type === "course" ? "End lesson" : "End chat";
  if ($("end").dataset.t !== endTxt) { $("end").dataset.t = endTxt; $("end").innerHTML = `<span class="full">${endTxt}</span><span class="short">End</span>`; $("end").setAttribute("aria-label", endTxt); }
  $("controls").hidden = type === "sales";
  $("salesEnd").hidden = type !== "sales" || !started;
}
function playPause() {
  if (!started) return;
  if (type === "webinar") {
    if (presenting) { busy++; clearTimeout(autoTimer); stopSpeaking(); if (abort) abort.abort(); presenting = false; thinking = false; }
    else if (nextSlide < bot.steps.length) { presenting = true; present(); }
  } else if (isPlaying() || (type === "course" && courseOn && step < bot.steps.length)) { busy++; clearTimeout(autoTimer); stopSpeaking(); if (abort) abort.abort(); thinking = false; courseOn = false; }
  else if (type === "course" && (courseOn = true)) handle(`(Page note: the learner pressed play on lesson ${curSlide + 1}, "${slideTitle(curSlide)}". Pick up teaching it where you left off.)`, { internal: true, slide: curSlide, play: true });
  updateControls(); setStatus();
}
$("playBtn").onclick = playPause;
let capsOn = true;
$("ccBtn").onclick = () => { capsOn = !capsOn; $("ccBtn").setAttribute("aria-pressed", String(capsOn)); };
document.addEventListener("keydown", e => {
  if (e.target.closest("input,textarea,dialog,select") || !started || e.metaKey || e.ctrlKey || e.altKey) return;
  if (type !== "sales" && e.key === "ArrowRight") { e.preventDefault(); goTo(curSlide + 1); }
  if (type !== "sales" && e.key === "ArrowLeft") { e.preventDefault(); goTo(curSlide - 1); }
  if (e.key === "k" || e.key === "K") { e.preventDefault(); playPause(); }
  if (e.key === "c" || e.key === "C") { e.preventDefault(); $("ccBtn").click(); }
});

// ---------- status, sound -------------------------------------------------------
function setStatus() {
  let v;
  if (tts && !ttsOff) v = platformSound && !soundOn ? "Claude voice, sound is off (speaker button at the top)" : "Claude voice";
  else if (synth && !synthBroken && !ttsOff) v = "the browser's voice";
  else v = "none in this app (captions only). Claude's voice plays in Chrome or Edge on a computer";
  $("status").textContent = `Brain: ${sample ? "Claude" : "offline keyword responder"} · Voice: ${v}.${voiceNote ? " " + voiceNote : ""}`;
  $("hear").hidden = !(started && tts && !ttsOff && lastUnheard && voiceNote);
  $("capsOnly").hidden = !started || !((!tts || ttsOff) && (synthBroken || !synth || ttsOff));
}
$("form").onsubmit = e => { e.preventDefault(); const t = $("text").value; $("text").value = ""; handle(t); };
$("hear").onclick = e => {
  e.stopPropagation();
  if (!tts) return;
  const text = lastUnheard || greeting(); lastUnheard = ""; voiceNote = ""; ttsOff = false; setStatus();
  const l = makeLine(text); lines.set(l.id, l);
  tts.speak([{ text, id: l.id, voice: claudeVoice() }]).catch(e => { voiceNote = VOICE_ERR[e?.code === "stopped" ? e.reason : e?.code] || ""; lastUnheard = text; setStatus(); });
};

// ---------- tabs (course) --------------------------------------------------------
function selectTab(k) {
  for (const t of ["T", "L", "N"]) { $("tab" + t).setAttribute("aria-selected", String(t === k)); $("pane" + t).hidden = t !== k; }
}
for (const t of ["T", "L", "N"]) $("tab" + t).onclick = () => selectTab(t);
$("notes").oninput = () => { try { localStorage.setItem(`${KEY}-notes`, $("notes").value); } catch {} };

// ---------- start / end ----------------------------------------------------------
let micStop = null, ended = false, t0 = 0;
function start() {
  if (started) return;
  if (ended) { ended = false; const keep = resumeAt, kp = picked; resetView(); resumeAt = keep; picked = kp; }
  started = true; t0 = performance.now();
  show("stage");
  for (const id of ["text", "send"]) $(id).disabled = false;
  track("start");
  renderChips(); updateDock(); setStatus(); updateControls();
  begin();
}
$("start").onclick = start;
// Tapping the host always does something: before the start it starts; with a mic it listens;
// without one it opens the question box and says why. A ring flashes so the tap shows.
let talkFn = null, faceNoteT = null;
// A short line on the host's picture: what the mic heard, or why it stopped. ms 0 = until replaced.
function faceNote(msg, ms) {
  const n = $("micNote"); clearTimeout(faceNoteT);
  n.textContent = msg; n.hidden = !msg;
  if (msg && ms) faceNoteT = setTimeout(() => { n.hidden = true; }, ms);
}
$("face").addEventListener("click", e => {
  if (e.target.closest("button")) return;
  const f = $("face"); f.classList.remove("tapped"); void f.offsetWidth; f.classList.add("tapped");
  if (!started) { if (!ended) start(); return; }
  if (talkFn) { talkFn(); return; }
  const h = $("talkHint"); h.hidden = false;
  if (!noMic) h.textContent = "The mic is still getting ready. Type your question below, or tap again in a moment.";
  $("text").focus();
});
$("facePlay").onclick = e => { e.stopPropagation(); start(); };
$("face").addEventListener("click", e => { if (!started && !e.target.closest("button")) start(); });

function begin() {
  const r = resumeAt, n = bot.steps.length;
  if (type === "webinar" && n) {
    presenting = true; nextSlide = r > 0 ? r - 1 : 0; ui.slide(nextSlide, true); updateControls();
    const my = ++busy;
    say(greeting(), null, my).then(() => scheduleNext(my));
    return;
  }
  if (type === "course" && n) {
    const k = r > 0 ? r - 1 : 0; ui.slide(k); step = k; courseOn = true;
    const my = ++busy;
    say(greeting(), null, my).then(() => { if (my === busy) handle(`(Page note: lesson ${k + 1} of ${n}, "${slideTitle(k)}", is now on screen. Teach it briefly, then check they understood.)`, { internal: true, slide: k }); });
    return;
  }
  say(greeting());
}

function clearCaps() { capText = ""; $("capText").textContent = ""; $("caps").hidden = true; }
function endSession() {
  busy++; presentTok++; clearTimeout(autoTimer); presenting = false; courseOn = false; thinking = false; clearCaps();
  stopSpeaking(); if (abort) abort.abort();
  if (micStop) micStop();
  started = false; ended = true;
  for (const id of ["text", "send"]) $(id).disabled = true;
  $("text").value = "";
  $("face").classList.remove("listening");
  const n = bot.steps.length, finished = type === "webinar" ? nextSlide >= n : type === "course" ? doneSet.size >= n : true;
  if (type !== "sales" && finished) { try { localStorage.removeItem(PROG_KEY()); } catch {} }
  resumeAt = 0; picked = false;
  const what = type === "webinar" ? "Webinar" : type === "course" ? "Lesson" : "Chat";
  log("tool", `${what} ended`);
  // end screen
  $("endEyebrow").textContent = finished ? "That's a wrap" : `${what} ended`;
  $("endTitle").textContent = type === "webinar" ? "Thanks for watching" : type === "course" ? (doneSet.size >= n ? "Course complete" : "Nice work today") : "Thanks for chatting";
  $("endLede").textContent = type === "sales" ? `If anything else comes up, ${bot.name} is here any time.` : "Here are the key points to take with you.";
  const rc = $("recap"); rc.textContent = "";
  if (type !== "sales") bot.steps.forEach((s, i) => { if (!quizOf(i)) rc.append(el("li", "", `${slideTitle(i)} — ${sentences(s.body)[0] || ""}`)); });
  if (type === "course" && quizAns.size) $("endLede").textContent = `You scored ${quizScore()} out of ${quizTotal()} on the quiz. Here are the key points to take with you.`;
  rc.hidden = !rc.children.length;
  $("endBook").hidden = !/^https:\/\//.test(bot.booking || ""); $("endBook").href = bot.booking || "#";
  $("again").textContent = type === "webinar" ? "↻ Watch again" : type === "course" ? "↻ Back to the course" : `↻ Talk to ${bot.name} again`;
  $("endOffer").hidden = !hasCheckout();
  $("eoTitle").textContent = offerName(); $("eoPrice").textContent = price() ? `${price()} · one-time` : "";
  fillIncl($("eoIncl")); $("eoJoin").href = bot.checkout || "#"; $("eoJoin").textContent = bot.cta || "Join now";
  $("eoGuar").textContent = bot.guarantee ? `🛡  ${bot.guarantee}` : "";
  const cert = type === "course" && n && bot.steps.every((_, i) => doneSet.has(i));
  $("cert").hidden = !cert;
  if (cert) { $("certCourse").textContent = bot.title || bot.business; $("certLine").textContent = `completed every lesson of ${bot.title || "the course"} · ${new Date().toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" })} · ${bot.business}`; }
  $("offer").hidden = true;
  $("dock").hidden = true; document.body.classList.remove("has-dock");
  show("ended");
  updateControls(); setStatus();
  clearTimeout(wrapTimer);
  if ((finished || (type === "course" && step >= n)) && bot.next_url && type !== "sales") {
    $("nextH").textContent = bot.next_title || "The next lesson";
    $("nextP").textContent = `You finished ${bot.title || "this course"}. Ready to keep going?`;
    $("nextGo").href = bot.next_url; $("nextGo").target = /^https:/.test(bot.next_url) ? "_blank" : "_self";
    setTimeout(() => { if (ended && !$("nextDlg").open) $("nextDlg").showModal(); }, 900);
  }
}
$("end").onclick = endSession;
$("endChat").onclick = endSession;
$("again").onclick = () => { ended = false; resetView(); };
$("endMail").onclick = () => openEmail();
try { $("certName").value = localStorage.getItem(`${KEY}-certname`) || ""; } catch {}
$("certName").oninput = () => { try { localStorage.setItem(`${KEY}-certname`, $("certName").value); } catch {} };

// ---------- email ------------------------------------------------------------------
function openEmail() { $("emailH").textContent = type === "sales" ? "Get the details by email" : "Get the notes by email"; $("emailDlg").showModal(); }
$("emailBtn").onclick = openEmail;
$("emailDlg").onclose = () => {
  const f = $("emailForm"), email = f.email.value.trim();
  if ($("emailDlg").returnValue === "save" && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { ui.lead(email); f.reset(); }
};

// ---------- host tools ------------------------------------------------------------
function openHost() {
  $("hostDrawer").hidden = false; $("scrim").hidden = false; renderStats(); renderRecInfo(); setStatus(); $("hostClose").focus();
  renderSpend();
  if (SRV && OWNER) api(`/api/bots/${SRV.slug}/stats?type=${type}`).then(r => r.ok ? r.json() : null).then(x => { if (x) { stats[type] = x; renderStats(); } }).catch(() => {});
}
if (SRV && !OWNER) $("hostBtn").hidden = true;          // visitors never see host tools
if (SRV && OWNER) {
  $("ownerBox").hidden = false; $("statsScope").textContent = "· all visitors"; $("statsReset").hidden = true;
  if (!SRV.bot) persist();                               // first visit: save the starting content
  $("visitorLink").value = location.origin + location.pathname;
  $("portraitBtn").onclick = async () => {
    const f = $("portraitFile").files[0], msg = $("portraitMsg");
    if (!f) { msg.textContent = "Choose a photo first."; return; }
    if (!$("portraitOk").checked) { msg.textContent = "Tick the box to confirm you have the right to use this face."; return; }
    msg.textContent = "Building the face… (about 10 seconds)";
    const r = await fetch(`/api/bots/${SRV.slug}/portrait`, { method: "POST", headers: { Authorization: `Bearer ${OWNER}`, "X-Portrait-Consent": "yes", "Content-Type": f.type || "image/jpeg" }, body: f });
    const j = await r.json().catch(() => ({}));
    msg.textContent = r.ok ? "Done. Reloading with the new face…" : j.detail || "That didn't work.";
    if (r.ok) { bot.avatar = "own"; persist(); setTimeout(() => location.reload(), 1500); }
  };
  // Host picker: a face from the library (tools/add_avatar.py), or the owner's own uploaded photo.
  api("/api/avatars").then(r => r.ok ? r.json() : []).then(list => {
    if (!Array.isArray(list) || !list.length) return;
    const sel = $("hostPick"); $("hostField").hidden = false;
    const opts = list.map(h => [h.id, h.name]);
    if (bot.avatar === "own") opts.unshift(["own", "My uploaded photo"]);
    sel.replaceChildren(...opts.map(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; return o; }));
    sel.value = opts.some(([v]) => v === bot.avatar) ? bot.avatar : opts[0][0];
    sel.onchange = async () => {
      const id = sel.value;
      if (id === "own") { bot.avatar = "own"; persist(); setTimeout(() => location.reload(), 900); return; }
      const r = await fetch(`/avatars/${encodeURIComponent(id)}.json`);
      if (r.ok && setAvatar(await r.json())) { bot.avatar = id; persist(); }
    };
  });
  $("leadsBtn").onclick = async () => {
    const r = await api(`/api/bots/${SRV.slug}/leads.csv`); if (!r.ok) return;
    const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = `leads-${SRV.slug}.csv`;
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  };
}
function renderSpend() {
  if (!(SRV && OWNER)) return;
  api(`/api/bots/${SRV.slug}/spend`).then(r => r.ok ? r.json() : null).then(x => {
    if (!x) return;
    const by = Object.fromEntries(x.items.map(i => [i.kind, i.usd]));
    const f = v => "$" + (v || 0).toFixed(2);
    $("spendInfo").textContent = `This month: ${f(x.total_usd)} of your ${f(x.cap_usd)} limit (AI answers ${f(by.claude)}, live voice ${f(by.voice)}, recordings ${f(by.recording)}, listening ${f(by.listening)}).`;
  }).catch(() => {});
}
function closeHost() { $("hostDrawer").hidden = true; $("scrim").hidden = true; }
$("hostBtn").onclick = openHost; $("hostClose").onclick = closeHost; $("scrim").onclick = closeHost;
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("hostDrawer").hidden) closeHost(); });
document.querySelectorAll("[data-type]").forEach(b => b.onclick = () => { type = b.dataset.type; persist(); ended = false; resetView(); renderStats(); renderRecInfo(); });
$("accent").oninput = () => { bot.accent = $("accent").value; persist(); applyBrand(); };
$("scheme").replaceChildren(...SCHEMES.map(x => { const o = document.createElement("option"); o.value = x.id; o.textContent = x.name; return o; }));
// Voice: one of Claude's voices, or the browser's own (free, and different on every device).
function renderVoicePick() {
  if (!tts || SRV) return;
  const sel = $("voicePick"), cur = CLAUDE_VOICES.includes(bot.voice) || bot.voice === "browser" ? bot.voice : claudeVoice();
  sel.replaceChildren(...[...CLAUDE_VOICES.map(v => [v, `Claude voice: ${v[0].toUpperCase() + v.slice(1)}`]), ["browser", "This device's voice"]]
    .map(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; return o; }));
  sel.value = cur; $("voiceBox").hidden = false;
  sel.onchange = () => { bot.voice = sel.value; persist(); };
}
$("voiceTest").onclick = () => { stopSpeaking(); speak(`Hi, I'm ${bot.name}. Welcome to ${bot.business}. Let's get started with your first lesson.`); };
$("scheme").onchange = () => { bot.theme = $("scheme").value; bot.accent = ""; persist(); applyBrand(); renderSlide(curSlide); };
$("logoTxt").oninput = () => { bot.logo = $("logoTxt").value.trim().slice(0, 2); persist(); applyBrand(); renderSlide(curSlide); };
function renderRecInfo() {
  const all = scriptLines(), have = all.filter(x => recordedUrl(x)).length;
  $("recInfo").textContent = `${all.length} lines are scripted (slides, lessons, check-ins, FAQ answers): ${have} have a recording. `
    + (have === all.length ? "Every scripted line plays from a file, at no voice cost." : "Lines without a recording use the live voice. Record them once with tools/prerecord_narration.py.");
}
// In Claude the file goes through the downloads capability; on your own site, a normal download.
let downloads; const dlReady = window.claude && claude.use ? claude.use("downloads").then(d => (downloads = d)).catch(() => (downloads = null)) : Promise.resolve(downloads = undefined);
if (SRV && OWNER) $("recScript").textContent = SRV.features.record ? "Record the missing lines now" : "Recording needs a Cartesia key on the server";
$("recScript").onclick = async () => {
  if (SRV && OWNER) {
    if (!SRV.features.record) return;
    const b = $("recScript"); b.disabled = true; $("recInfo").textContent = "Recording… this takes a few seconds per line.";
    try {
      const r = await api(`/api/bots/${SRV.slug}/record`, { method: "POST", body: { lines: scriptLines() } });
      const m = await r.json();
      if (!r.ok) { $("recInfo").textContent = m.detail || "Recording failed."; return; }
      for (const x of m.lines) recordings[recKey(x.text)] = m.base + x.file;
      renderRecInfo();
    } catch { $("recInfo").textContent = "Recording failed."; } finally { b.disabled = false; }
    return;
  }
  const filename = `narration-script-${type}.json`, data = JSON.stringify({ bot: bot.business, type, lines: scriptLines() }, null, 2);
  if (downloads === undefined && window.claude) await dlReady;
  if (downloads) { downloads.save({ filename, data }).catch(() => { $("recInfo").textContent = "The download was cancelled or blocked."; }); return; }
  if (window.claude) { $("recInfo").textContent = "Downloads aren't available in this view."; return; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], { type: "application/json" })); a.download = filename;
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
};
// Pre-recorded narration that ships with the page (listed by build.py from narration/manifest.json).
try {
  const m = JSON.parse($("narrationData").textContent);
  for (const x of m.lines || []) if (x && typeof x.text === "string" && /^[\w.-]+$/.test(String(x.file || "")))
    recordings[recKey(x.text)] = (m.base || "narration/") + x.file;
} catch {}
$("statsReset").onclick = () => { stats[type] = undefined; try { localStorage.setItem(STATS_KEY, JSON.stringify(stats)); } catch {} renderStats(); };

// Capabilities light up when the platform offers them.
(async () => {
  const CAP = SRV ? serverCaps() : window.claude;
  if (!CAP?.use) return;
  CAP.use("sample").then(s => { if (s) { sample = s; setStatus(); } });
  CAP.use("tts").then(t => {
    if (!t) return; tts = t;
    t.onLine(({ id }) => { const now = performance.now(); finishLine(current, now); const l = lines.get(id); if (l) { current = l; l.mode = "ms"; l.start = now; l.posMs = 0; l.posAt = now; } });
    t.onPosition(({ ms }) => { if (current) { current.posMs = ms; current.posAt = performance.now(); } });
    t.onState(({ state, reason }) => {
      speakingNow = state === "speaking";
      if (state === "idle") {
        finishLine(current, performance.now());
        if (reason && VOICE_ERR[reason]) { voiceNote = VOICE_ERR[reason]; setStatus(); }
      }
    });
    renderVoicePick();
    if (t.soundButton) t.soundButton($("soundSlot")).then(drawn => { platformSound = drawn; setStatus(); }).catch(() => {});
    if (t.onSound) t.onSound(({ drawn, on }) => { platformSound = drawn; soundOn = on; if (on) voiceNote = ""; setStatus(); });
    setStatus();
  });
  // No time limit: Claude's app can take a while to offer the mic, and a tap before then opens the question box.
  CAP.use("dictation").catch(() => null).then(d => {
    if (PREVIEW) return;                             // in the console's preview the console's Talk button listens
    if (!d) {                                        // no mic here: tapping the host opens the question box
      noMic = true; const h = $("talkHint");
      h.textContent = "Voice input isn't available here. Type your question, or use the mic on your keyboard."; h.hidden = false;
      return;
    }
    const mic = $("mic"); mic.hidden = false;
    $("talkHint").hidden = false;
    let heard = "", state = "idle", quiet = null, noteT = null;
    // Says under the box why the mic stopped or didn't start, then puts the usual hint back.
    const micNote = msg => { const h = $("talkHint"), was = `Press Space or tap ${bot.name}, then talk. It sends when you pause.`;
      h.textContent = msg; h.hidden = false; faceNote(msg, msg.length > 90 ? 12000 : 6000); clearTimeout(noteT); noteT = setTimeout(() => { h.textContent = was; }, msg.length > 90 ? 20000 : 7000); log("tool", msg); };
    // Plain words for why the mic stopped or never started. Blocked-mic notes stay up longer.
    const micWhy = (r, start) => ({
      not_granted: "The mic is blocked. Allow the microphone for this page (the icon by the address bar, or your phone's Settings), then tap " + bot.name + " again.",
      service_off: "Voice typing is off on this device. On iPhone turn on Settings → General → Keyboard → Enable Dictation (and Siri), then try again.",
      unavailable: "Voice input isn't available here. Type your question, or use the mic on your keyboard.",
      no_mic: "No microphone was found. Check that one is connected and not used by another app.",
      no_speech: `I didn't hear anything. Tap ${bot.name} and start talking right away.`,
      network: "Voice typing needs an internet connection. Check it and try again.",
      busy: `The mic was still busy. Tap ${bot.name} again.`,
      no_answer: "The browser didn't turn the mic on. Check it's allowed for this page, or type your question below.",
    }[r] || `The mic ${start ? "didn't start" : "stopped"} (${r}). Tap ${bot.name} to try again.`);
    const PAUSE_MS = 1300;              // this long without new words = you've finished
    const showText = partial => { const t = (heard + (partial ? " " + partial : "")).trim(); $("text").value = t; if (t) faceNote("“" + t + "”", 0); };
    let stopAsked = false, stopAt = 0, startAt = 0, retries = 0;
    const askStop = () => { stopAsked = true; stopAt = performance.now(); d.stop().catch(() => {}); };
    const armPause = () => { clearTimeout(quiet); if (heard || $("text").value) quiet = setTimeout(askStop, PAUSE_MS); };
    d.onPartial(({ text }) => { showText(text); armPause(); });
    d.onFinal(({ text }) => { heard = (heard + text).trim(); showText(""); armPause(); });
    d.onState(({ state: st, reason }) => {
      state = st; micOn = st !== "idle";
      const on = st === "starting" || st === "listening";
      mic.classList.toggle("on", on); $("face").classList.toggle("listening", on);
      mic.setAttribute("aria-label", st === "listening" ? "Listening… press again to send" : st === "starting" ? "Starting the microphone…" : "Talk (Space)");
      if (st === "listening") faceNote(heard ? "“" + heard + "”" : "Listening… go ahead", 0);
      if (st !== "idle") return;
      clearTimeout(quiet);
      // Phones close the mic after a second of quiet. If it closed on its own before any words, open it again (twice at most).
      if (!stopAsked && !heard.trim() && started && retries < 2 && performance.now() - startAt < 8000 && !["not_granted", "unavailable", "viewer_stopped", "hidden"].includes(reason)) {
        retries++; d.start().then(() => {}, () => { micNote(`I didn't catch that. Tap ${bot.name} and start talking right away.`); afterMic(""); }); return;
      }
      faceNote("", 0);
      if (reason && !["stopped", "completed", "viewer_stopped"].includes(reason) && !heard.trim()) micNote(micWhy(reason));
      else if (!stopAsked && !heard.trim() && started) micNote(`I didn't catch that. Tap ${bot.name} and start talking right away.`);
      const t = heard.trim(); heard = ""; $("text").value = "";
      afterMic(t);
    });
    function afterMic(t) {
      if (t) handle(t);
      else if (presenting && started) present();          // opened the mic but said nothing: carry on
      else if (type === "course" && courseOn && started) scheduleCourse(busy, curSlide, 2500);
    }
    // Must run straight from the click or key press: nothing awaited first.
    const talk = () => {
      if (!started) return;
      if (state !== "idle") {
        // pressing again sends now; if the mic never reported stopping, the next press starts it afresh
        if (!(stopAsked && performance.now() - stopAt > 1500)) { askStop(); return; }
        state = "idle";
      }
      stopSpeaking(); busy++; if (abort) abort.abort(); thinking = false;   // talking over Maya stops her
      heard = ""; stopAsked = false; startAt = performance.now(); retries = 0;
      d.start().catch(e => { micNote(micWhy(e?.code || e?.message || "unknown", true)); });
    };
    mic.onclick = talk;
    micStop = () => { heard = ""; clearTimeout(quiet); if (state !== "idle") askStop(); };
    talkFn = talk;
    document.addEventListener("keydown", e => {
      if (e.code !== "Space" || e.repeat || e.target.closest("input,textarea,button,dialog,a")) return;
      if (!started) return;
      e.preventDefault(); talk();
    });
  });
})();

// ---------- on the Bot Builder server: the same capabilities, our own backend --------
function serverCaps() {
  const f = SRV.features || {};
  return { use: async name =>
    name === "sample" ? (f.ai ? serverAsk : null)          // the page calls serverAsk itself (see claudeReply)
    : name === "dictation" ? makeDictation(f.stt)
    : null };
}
// Push-to-talk: listens only while the visitor talks. The browser's own speech recognition
// is free (Chrome, Edge, Safari); elsewhere the clip goes to the server (Deepgram, billed per second).
function makeDictation(serverStt) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR && !(serverStt && window.MediaRecorder && navigator.mediaDevices)) return null;
  const h = { partial: () => {}, final: () => {}, state: () => {} };
  let rec = null, state = "idle";
  const set = (st, reason) => { state = st; h.state({ state: st, reason }); };
  const d = {
    onPartial: fn => (h.partial = fn), onFinal: fn => (h.final = fn), onState: fn => (h.state = fn),
    async stop() { if (rec) rec.stop(); },
    async start() {
      if (state !== "idle") return;
      if (SR) {
        // iPhone and iPad drop "continuous" listening, so there one phrase is one turn (it sends when you pause anyway).
        rec = new SR(); rec.continuous = !/iPhone|iPad|iPod/.test(navigator.userAgent) && !(navigator.maxTouchPoints > 1 && /Mac/.test(navigator.userAgent));
        rec.interimResults = true; rec.lang = "en-US";
        let why = "";
        const stuck = setTimeout(() => { if (state === "starting") { try { rec && rec.abort(); } catch {} rec = null; set("idle", "no_answer"); } }, 5000);
        rec.onstart = () => { clearTimeout(stuck); set("listening"); };
        rec.onresult = e => { for (let i = e.resultIndex; i < e.results.length; i++) { const r = e.results[i]; if (r.isFinal) h.final({ text: r[0].transcript + " " }); else h.partial({ text: r[0].transcript }); } };
        rec.onerror = e => { why = { "not-allowed": "not_granted", "service-not-allowed": "service_off", "audio-capture": "no_mic", "no-speech": "no_speech", network: "network" }[e.error] || (e.error === "aborted" ? "" : e.error || ""); };
        rec.onend = () => { clearTimeout(stuck); rec = null; if (state !== "idle") set("idle", why); };
        set("starting");
        try { rec.start(); } catch (e) { rec = null; set("idle", "busy"); throw { code: "busy" }; }
        return;
      }
      set("starting");
      let stream;
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
      catch { set("idle", "not_granted"); throw { code: "not_granted" }; }
      const chunks = [], mr = new MediaRecorder(stream);
      const ac = new AudioContext(), an = ac.createAnalyser(); ac.createMediaStreamSource(stream).connect(an);
      const buf = new Float32Array(an.fftSize); let spoke = false, quietAt = performance.now(); const t0 = performance.now();
      const vad = setInterval(() => {                     // stop after 1.3 s of quiet, or 15 s
        an.getFloatTimeDomainData(buf); let e = 0; for (const x of buf) e += x * x;
        const loud = Math.sqrt(e / buf.length) > 0.02, now = performance.now();
        if (loud) { spoke = true; quietAt = now; }
        if ((spoke && now - quietAt > 1300) || (!spoke && now - t0 > 6000) || now - t0 > 15000) mr.stop();
      }, 100);
      mr.ondataavailable = e => e.data.size && chunks.push(e.data);
      mr.onstop = async () => {
        clearInterval(vad); stream.getTracks().forEach(t => t.stop()); ac.close(); rec = null;
        if (spoke && chunks.length) {
          set("processing");
          try {
            const r = await fetch(`/api/bots/${SRV.slug}/stt`, { method: "POST", headers: { "Content-Type": mr.mimeType || "audio/webm" }, body: new Blob(chunks, { type: mr.mimeType }) });
            const j = r.ok ? await r.json() : null; if (j && j.text) h.final({ text: j.text });
          } catch {}
        }
        set("idle");
      };
      rec = mr; mr.start(); set("listening");
    } };
  return d;
}

// ---------- editor ----------------------------------------------------------------
const ef = $("editForm");
$("editBtn").onclick = () => {
  ef.name.value = bot.name; ef.business.value = bot.business; ef.about.value = bot.about; ef.offer.value = bot.offer;
  ef.tagline.value = bot.tagline || ""; ef.includes.value = (bot.includes || []).join("\n"); ef.guarantee.value = bot.guarantee || ""; ef.booking.value = bot.booking || "";
  ef.faq.value = bot.faq.map(x => `Q: ${x.q}\nA: ${x.a}`).join("\n\n");
  ef.steps.value = bot.steps.map(s => `${s.title}\n${s.body}`).join("\n\n");
  ef.testimonials.value = (bot.testimonials || []).map(t => `${t.quote} — ${t.name}`).join("\n");
  ef.checkout.value = bot.checkout || ""; ef.title.value = bot.title || ""; ef.cta.value = bot.cta || "";
  $("stepsLabel").firstChild.textContent = type === "course" ? "Lessons " : "Slides ";
  closeHost(); $("edit").showModal();
};
$("reset").onclick = () => { bot = Object.assign({}, SAMPLE); doneSet = new Set(); saveDone(); try { for (const t of TYPES) localStorage.removeItem(`${KEY}-progress-${t}`); } catch {} persist(); $("edit").close(); resetView(); };
$("edit").onclose = () => {
  if ($("edit").returnValue !== "save") return;
  const faq = [], cur = {};
  for (const raw of ef.faq.value.split("\n")) {
    const line = raw.trim();
    if (/^q[:.]/i.test(line)) { if (cur.q && cur.a) faq.push({ q: cur.q, a: cur.a }); cur.q = line.slice(2).trim(); cur.a = ""; }
    else if (/^a[:.]/i.test(line)) cur.a = line.slice(2).trim();
    else if (line && cur.q) cur.a = (cur.a + " " + line).trim();
  }
  if (cur.q && cur.a) faq.push({ q: cur.q, a: cur.a });
  const steps = ef.steps.value.split(/\n\s*\n/).map(b => b.trim()).filter(Boolean).map(b => { const [t, ...r] = b.split("\n"); return { title: t.trim(), body: r.join(" ").trim() }; });
  const testimonials = ef.testimonials.value.split("\n").map(l => l.trim()).filter(Boolean).map(l => { const m = l.split(/\s+[—–-]\s+/); return { quote: m[0].replace(/^["“]|["”]$/g, ""), name: m.slice(1).join(" — ") || "Customer" }; });
  const url = ef.checkout.value.trim(), book = ef.booking.value.trim();
  bot = { ...bot, title: ef.title.value.trim().slice(0, 80), tagline: ef.tagline.value.trim().slice(0, 200), cta: ef.cta.value.trim().slice(0, 40) || "Join now", name: ef.name.value.trim().slice(0, 40) || "Maya", business: ef.business.value.trim().slice(0, 80) || "Your business",
    about: ef.about.value.slice(0, 4000), offer: ef.offer.value.slice(0, 2000), faq, steps, testimonials: testimonials.slice(0, 6),
    includes: ef.includes.value.split("\n").map(x => x.trim()).filter(Boolean).slice(0, 8), guarantee: ef.guarantee.value.trim().slice(0, 80),
    booking: /^https:\/\//.test(book) ? book : "", checkout: /^https:\/\//.test(url) ? url : "" };
  persist(); ended = false; resetView();
};

// =================================================================================
// Animation: mouth, blinks, idle life, captions
// =================================================================================
let nextBlink = performance.now() + 1500, blinkTwice = false, mouth = { ...REST }, lastLine = null, capText = "", capAt = 0;
const nod = { at: 0 };
function frame(now) {
  requestAnimationFrame(frame);
  const talking = current && !current.done;
  if (talking) thinking = false;
  offerOnCue();
  let target = REST;
  if (talking) { const u = lineU(current, now); target = u <= current.vis.units + 1 ? shapeAt(current, u) : REST; }
  const t = now / 1000;
  // idle life: a slow, slight smile and the occasional lip press
  const idle = !talking ? { open: 0, width: .07 + .05 * Math.sin(t * .7) + (micOn ? .12 : 0), press: thinking ? .12 + .06 * Math.sin(t * 3) : .02 * (Math.sin(t * .33) > .92), tuck: 0, teeth: 0 } : null;
  if (idle) target = idle;
  for (const k in mouth) mouth[k] += ((target[k] ?? 0) - mouth[k]) * .55;
  // blinks, sometimes double
  if (now > nextBlink + 250) { if (blinkTwice) { blinkTwice = false; nextBlink = now + 120; } else { blinkTwice = Math.random() < .18; nextBlink = now + 2200 + Math.random() * 3200; } }
  const dt = (now - nextBlink) / 200, blink = dt >= 0 && dt <= 1 ? Math.sin(Math.PI * dt) : 0;
  drawFace(mouth, blink);
  // camera: breathing, drift, nods while listening, a tilt while thinking, emphasis while talking
  if (!reduceMotion) {
    const amp = talking ? 1 + mouth.open * 1.4 : 1;
    let y = 1.1 * Math.sin(t * 1.5) * amp, x = .6 * Math.sin(t * .37), r = (.35 * Math.sin(t * .23) + .18 * Math.sin(t * .71)) * amp, s = 1.012 + .005 * Math.sin(t * 1.5);
    if (micOn) { if (now - nod.at > 2300) nod.at = now; const p = (now - nod.at) / 600; if (p < 1) y += 3.2 * Math.sin(Math.PI * p); s += .01; }
    if (thinking) r += 1.1;
    $("cam").style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px) rotate(${r.toFixed(3)}deg) scale(${s.toFixed(4)})`;
  }
  // a new line started: reveal the next point on the slide
  if (current !== lastLine) {
    lastLine = current;
    const m = current && current.meta;
    if (m && m.slide === curSlide && m.item != null && revealed !== null) setReveal(Math.max(revealed, Math.min(m.item, $("slideCard").querySelectorAll(".item").length - 1)));
  }
  // captions follow the spoken words
  let txt = "";
  if (capsOn && talking) {
    const u = lineU(current, now), at = current.vis.at;
    let c = 0; while (c < at.length - 1 && at[c] <= u) c++;
    txt = current.text.slice(0, c) + (current.text.slice(c).match(/^\S*/) || [""])[0];
    const w = txt.split(/\s+/), max = innerWidth < 640 ? 9 : 14; if (w.length > max) txt = "…" + w.slice(1 - max).join(" ");
    capAt = now;
  } else if (capsOn && capText && now - capAt < 900) txt = capText;
  if (txt !== capText) { capText = txt; $("capText").textContent = txt; $("caps").hidden = !txt; }
  $("think").hidden = !(thinking && started);
  // state tag and controls
  const stTxt = !started ? "" : micOn ? "Listening" : thinking ? "Thinking" : talking ? "" : "";
  if ($("stateTag").dataset.v !== stTxt) {
    $("stateTag").dataset.v = stTxt; $("stateTag").hidden = !stTxt; $("stateTag").textContent = "";
    if (stTxt) { const b = el("span", "bars"); b.append(el("i"), el("i"), el("i")); $("stateTag").append(b, stTxt); }
  }
  if (started) {
    const sec = Math.floor((now - t0) / 1000), c = `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
    if ($("clock").textContent !== c) $("clock").textContent = c;
    updateControls();
  }
}
// ---------- live preview in the admin console's builder ---------------------
if (PREVIEW) {
  $("hostBtn").hidden = true;
  let consoleMic = false;
  const consoleMicHint = () => { if (!consoleMic) return; $("talkHint").textContent = "Press Talk above this preview, then speak. It sends when you pause."; $("talkHint").hidden = false; };
  addEventListener("message", e => {
    const d = e.source === window.parent ? e.data : null;
    if (!d || d.bb !== "preview" || !d.bot || typeof d.bot !== "object") return;
    if (TYPES.includes(d.type)) type = d.type;
    bot = Object.assign({}, SAMPLE, d.bot);
    if (d.avatar) setAvatar(d.avatar);                  // the host picked in the builder
    resetView(); consoleMicHint();
  });
  // The mic: only the console may start it (browsers allow it only from a click on that page),
  // so the console's Talk button listens and sends the words here, as the visitor's own mic would.
  addEventListener("message", e => {
    const d = e.source === window.parent ? e.data : null;
    if (!d || typeof d.bb !== "string") return;
    const face = $("face");
    if (d.bb === "micOK") { consoleMic = true; consoleMicHint(); }
    if (d.bb === "listen") {
      if (!started) { window.parent.postMessage({ bb: "notStarted" }, "*"); return; }
      stopSpeaking(); busy++; if (abort) abort.abort(); thinking = false;
      micOn = true; face.classList.add("listening");
    }
    if (d.bb === "heard" && typeof d.text === "string") $("text").value = d.text.slice(0, 2000);
    if (d.bb === "say") {
      micOn = false; face.classList.remove("listening"); $("text").value = "";
      const said = typeof d.text === "string" ? d.text.trim().slice(0, 2000) : "";
      if (!started) return;
      if (said) handle(said); else if (presenting) present();     // opened the mic but said nothing: carry on
    }
  });
  window.parent.postMessage({ bb: "ready" }, "*");
}
requestAnimationFrame(frame);
resetView();
}
