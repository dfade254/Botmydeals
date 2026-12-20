"""Every sentence a course page can say from its script (not Claude's answers), so the voice
function only ever voices these, or Claude's own signed answers. Mirrors the page's lines in
web_demo/parts/ui.js and engine.js (greeting, offlinePresent, offlineReply, quiz, check-ins);
a line missed here is still spoken, in the browser's voice."""
import re
from botbuilder import content

LETTERS = "ABCDEF"
split = lambda t: [s.strip() for s in re.split(r"(?<=[.!?])\s+", str(t or "").strip()) if s.strip()]
norm = lambda t: re.sub(r"\s+", " ", str(t)).strip()
FIXED = ["Does that make sense? Ask me anything, or I'll keep going.",
         "Any questions so far? If not, I'll keep going.", "Did that make sense? Jump in anytime.", "Ready for the next one?",
         "That's everything.", "Any questions?", "That's the end of the webinar.", "Tap or say your answer.",
         "That's right! Correct, nice work! Yes, exactly right! Not quite.",
         "Thanks, I've noted your email so the team can follow up.",
         "Great. I've put the checkout button on your screen. Any questions before you go ahead?",
         "There's no checkout page yet, but I can note your email for the team.",
         "I'm not sure about that one. If you share your email, I can have the team get back to you.",
         "Sorry, I'm a little busy right now. Could you ask again in a moment?",
         "Sorry, I lost my train of thought. Could you say that again?",
         "Welcome! Welcome back! Let's pick up where we left off, and jump in with a question anytime.",
         "Jump in with a question anytime. Stop me any time with a question. What would you like to know?",
         "Let's get started, and jump in with a question anytime."]


def quiz(step):
    if not re.match(r"^\s*\[quiz\]", step["title"], re.I):
        return None
    parts = split(step["body"])
    q = next((i for i, p in enumerate(parts) if p.endswith("?")), -1)
    opts = [re.sub(r"\.$", "", p).strip() for p in parts[q + 1:]][:6] if q >= 0 else []
    if len(opts) < 2 or sum(o.startswith("*") for o in opts) != 1:
        return None
    return [re.sub(r"^\*\s*", "", o) for o in opts]


def lines(b: dict, type_: str) -> list[str]:
    unit = "lesson" if type_ == "course" else "slide"
    out = []
    add = lambda t: out.extend(split(t))
    for t in FIXED + [b["about"], b["offer"]] + [x["a"] for x in b["faq"]]:
        add(t)
    add(f"I'm an AI assistant for {b['business']}, shown as an animated avatar.")
    add(f"Hi, I'm {b['name']}, an AI assistant for {b['business']}.")
    add(f"Hi, I'm {b['name']}, your AI course assistant for {b['business']}.")
    add(f"I'm {b['name']}, an AI presenter for {b['business']}.")
    add(f"I'm {b['name']}, your AI course assistant for {b['business']}.")
    n_quiz = 0
    for i, s in enumerate(b["steps"]):
        t = content.slide_title(s)
        add(s["body"])
        out += [f"{t}.", f"Let's start with {unit} {i + 1}, {t}.", f"Let's pick up at lesson {i + 1}, {t}.", f"Let's begin with lesson 1, {t}."]
        opts = quiz(s)
        if opts:
            n_quiz += 1
            out += [f"Option {LETTERS[j]}: {o}." for j, o in enumerate(opts)] + [f"The answer is {LETTERS[j]}, {o}." for j, o in enumerate(opts)]
    out += [f"You scored {k} out of {n_quiz} on the quiz." for k in range(n_quiz + 1)]
    return sorted({norm(x) for x in out if x})
