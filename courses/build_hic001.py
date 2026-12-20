"""Builds courses/hic-001.json: HIC 001, Introduction to Cannabis (Happy University), with its final quiz.

Each lesson is a title and 3 to 7 short sentences; every sentence is one point on the slide and is spoken.
A "[quiz]" lesson is the question, then each choice as a sentence, with "*" before the right one."""
import json, pathlib, re

L = []
def lesson(title, *sentences):
    L.append({"title": title, "body": " ".join(sentences)})

QUIZ = []
def quiz(question, *choices):
    QUIZ.append((question, choices))

# ---------- the lessons ----------
lesson("[statement] Welcome to Happy University",
  "Before you can understand cannabis, you must first understand the plant.",
  "In this course, you will learn what cannabis is, how it grows, its different parts and what makes it unique.",
  "At the end there's a short quiz, so you can see what you've learned.")
lesson("What is cannabis?",
  "Cannabis is a naturally occurring flowering plant that has existed for thousands of years.",
  "Throughout history, humans have used cannabis for fiber, food, medicine and recreational purposes.",
  "Like most plants, cannabis needs light, water, nutrients and air to survive.",
  "Fun fact: cannabis and hops, the plant commonly used in beer, belong to the same plant family.")
lesson("[points] The parts of the plant",
  "The cannabis plant has six important parts.",
  "Roots absorb water and nutrients.",
  "The stem supports the plant.",
  "Branches support the leaves and flowers.",
  "Leaves absorb light and help produce energy.")
lesson("[cards] Flowers and trichomes",
  "Flowers are commonly referred to as buds.",
  "Trichomes are tiny resin-producing structures that give cannabis flowers their frosty appearance.",
  "Fun fact: what looks like tiny crystals on cannabis flowers are actually trichomes.")
lesson("Male and female plants",
  "Cannabis plants can develop male or female reproductive structures.",
  "Male plants produce pollen.",
  "Female plants produce flowers and can develop seeds when pollinated.",
  "Some cannabis plants can develop both male and female reproductive structures.")
lesson("Indica, sativa and hybrid",
  "Cannabis is commonly described using three categories.",
  "Indica is traditionally associated with shorter plants and broader leaves.",
  "Sativa is traditionally associated with taller plants and narrower leaves.",
  "Hybrid is a combination of different cannabis genetic lineages.",
  "Most modern cannabis varieties contain mixed genetics.",
  "These categories do not guarantee how cannabis will affect someone.")
lesson("[statement] Cannabinoids: THC and CBD",
  "Cannabis naturally produces compounds called cannabinoids and terpenes.",
  "THC is the primary compound responsible for intoxication.",
  "CBD is a compound that does not typically cause intoxication.")
lesson("Terpenes: the smell of cannabis",
  "Terpenes contribute to the smell of cannabis.",
  "Different cannabis varieties can have aromas similar to lemons, pine trees, berries, flowers or even diesel fuel.",
  "Fun fact: terpenes are not exclusive to cannabis.",
  "They are found throughout nature.")
lesson("The cannabis life cycle",
  "The cannabis plant goes through four basic stages of growth.",
  "Germination: the seed begins to sprout.",
  "Seedling: the young plant develops leaves.",
  "Vegetative: the plant grows larger and develops branches.",
  "Flowering: the plant develops reproductive structures.",
  "Each stage is part of the plant's natural life cycle.")

# ---------- the final quiz ----------
quiz("What type of plant is cannabis?", "*Flowering plant", "Mushroom", "Cactus")
quiz("What part of the plant absorbs water and nutrients?", "Flowers", "*Roots", "Leaves")
quiz("What gives cannabis flowers their frosty appearance?", "Seeds", "Pollen", "*Trichomes")
quiz("Which cannabis plants produce pollen?", "*Male", "Female", "Neither")
quiz("What is a cannabis flower commonly called?", "Root", "*Bud", "Stem")
quiz("What is the primary intoxicating compound in cannabis?", "CBD", "*THC", "Water")
quiz("What compounds contribute to the smell of cannabis?", "*Terpenes", "Proteins", "Vitamins")
quiz("What is the first stage of growth from a seed?", "Flowering", "Vegetative", "*Germination")

lesson("[statement] Final quiz",
  "Let's see what you remember.",
  f"There are {['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'][len(QUIZ)]} questions.",
  "Tap an answer, or just say the letter.")
for n, (q, choices) in enumerate(QUIZ, 1):
    lesson(f"[quiz] Question {n} of {len(QUIZ)}", q, *(c + "." for c in choices))

FAQ = [
  ("How long is this course?", "It's a short beginner course: nine quick lessons and an eight-question quiz. Most people finish in about fifteen to twenty minutes."),
  ("Do I need any experience?", "No. HIC 001 is for complete beginners, and there are no prerequisites."),
  ("What are trichomes?", "Tiny resin-producing structures on the plant. They're what make cannabis flowers look frosty, like they're covered in little crystals."),
  ("What is the difference between THC and CBD?", "THC is the primary compound responsible for intoxication. CBD is a compound that does not typically cause intoxication."),
  ("Is indica or sativa stronger?", "Neither label tells you that. Most modern varieties have mixed genetics, and these categories don't guarantee how cannabis will affect someone."),
  ("What are terpenes?", "Compounds that give cannabis its smell, like lemon, pine, berries or even diesel. They're found throughout nature, not just in cannabis."),
  ("What comes after this course?", "HIC 100, Cannabis Industry Foundations, which goes deeper into the plant, cultivation, testing, retail, regulation and safety."),
]

course = {"type": "course", "bot": {
  "title": "HIC 001: Introduction to Cannabis",
  "tagline": "Beginner level, no prerequisites. Learn what cannabis is, how it grows, its parts and what makes it unique, then test yourself with a short quiz.",
  "cta": "Continue to HIC 100", "name": "Daniel", "business": "Happy University", "logo": "h",
  "about": "Happy University, home of the Happy Institute of Cannabis, teaches HIC 001, Introduction to Cannabis: a beginner course with no prerequisites on what cannabis is, the parts of the plant, male and female plants, indica, sativa and hybrid, cannabinoids and terpenes, and the plant's life cycle, with a final quiz. The next course is HIC 100, Cannabis Industry Foundations.",
  "offer": "Congratulations! You have completed your first course at Happy University and learned the basic fundamentals of the cannabis plant. Every expert starts with the basics, and your next step is HIC 100, Cannabis Industry Foundations. Stay curious. Stay educated. Stay happy.",
  "includes": ["What cannabis is", "The six parts of the plant", "Male and female plants", "Indica, sativa and hybrid",
               "Cannabinoids and terpenes", "The life cycle", "An eight-question final quiz"],
  "faq": [{"q": q, "a": a} for q, a in FAQ], "steps": L,
  "checkout": "", "booking": "", "guarantee": "", "testimonials": [],
  "next_title": "HIC 100: Cannabis Industry Foundations", "next_url": "/b/hic-100/",
  "theme": "forest", "accent": "#f26a21", "avatar": "daniel",
  "cartesia_voice": "91da735e-a937-4ac3-b8a5-e584a94ec2d3"}}   # Daniel's cloned voice (Netlify voice function)

# Checks: the page and server limits, sentences the slide can split cleanly, and well-formed questions.
b = course["bot"]
assert len(L) <= 40 and len(b["faq"]) <= 30 and len(b["includes"]) <= 8, (len(L), len(b["faq"]))
for s in L:
    assert len(s["title"]) <= 100 and len(s["body"]) <= 1500, s["title"]
    assert not re.search(r"\b(e\.g|i\.e|U\.S|vs|etc)\.", s["title"] + " " + s["body"]), s["title"]
    parts = re.split(r"(?<=[.!?])\s+", s["body"])
    assert 3 <= len(parts) <= 7, (s["title"], len(parts))
    if s["title"].startswith("[cards]"): assert 2 <= len(parts) <= 4, s["title"]
    if s["title"].startswith("[quiz]"):
        assert parts[0].endswith("?") and sum(p.startswith("*") for p in parts[1:]) == 1, s["title"]
for f in b["faq"]: assert len(f["q"]) <= 200 and len(f["a"]) <= 600
out = pathlib.Path(__file__).with_name("hic-001.json")
out.write_text(json.dumps(course, indent=1, ensure_ascii=False))
words = sum(len((s["title"] + " " + s["body"]).split()) for s in L)
print(f"{out.name}: {len(L)} lessons ({len(QUIZ)} quiz questions), {len(b['faq'])} FAQ, {words} words ≈ {words / 150:.0f} min spoken")
