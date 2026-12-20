"""Builds the Netlify site: one page per course in courses/*.json, plus what the functions need.

    python3 netlify/build.py        (Netlify runs this; see netlify.toml)

Writes netlify/site/ (the pages) and netlify/functions/bots.generated.json (each bot's
instructions for Claude, built here from the saved content: never taken from the page)."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from botbuilder import content  # noqa: E402  (pure Python: no server packages needed)
import spoken  # noqa: E402  (netlify/spoken.py)

SITE = ROOT / "netlify" / "site"
HOME = "hic-100"                                          # the course shown at the site's root
esc = lambda s: s.replace("<", "\\u003c")

template = (ROOT / "web_demo" / "index.template.html").read_text()
bots, courses = {}, []
for f in sorted((ROOT / "courses").glob("*.json")):
    slug, raw = f.stem, json.loads(f.read_text())
    b, type_ = content.clean(raw["bot"]), raw["type"]
    av = ROOT / "web_demo" / "avatars" / f"{b['avatar']}.json"
    avatar = (av if av.exists() else ROOT / "web_demo" / "avatar.json").read_text()
    voice = str(raw["bot"].get("cartesia_voice", ""))[:64]      # the host's Cartesia voice id (not secret)
    srv = {"slug": slug, "type": type_, "bot": b, "features": {"ai": True, "tts": bool(voice), "stt": False, "record": False, "transcripts": True}}
    html = (template.replace("/*AVATAR*/", esc(avatar)).replace("/*NARRATION*/", '{"lines":[]}')
            .replace("/*SERVER*/", esc(json.dumps(srv))))
    for out in [SITE / "b" / slug / "index.html"] + ([SITE / "index.html"] if slug == HOME else []):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html)
    bots[slug] = {"type": type_, "system": content.system_prompt(b, type_), "tools": content.tools(b, type_),
                  "steps": len(b["steps"]), "voice": voice, "lines": spoken.lines(b, type_) if voice else []}
    courses.append({"slug": slug, "title": b["title"], "lessons": [content.slide_title(x) for x in b["steps"]]})
    print(f"{slug}: {type_}, {len(b['steps'])} lessons, {len(html) // 1024} KB")
(ROOT / "netlify" / "functions" / "bots.generated.json").write_text(json.dumps(bots))
# The owner's private session viewer (its data needs the LEADS_KEY).
admin = (ROOT / "netlify" / "admin.html").read_text().replace("/*COURSES*/[]", esc(json.dumps(courses)))
(SITE / "admin").mkdir(parents=True, exist_ok=True)
(SITE / "admin" / "index.html").write_text(admin)
