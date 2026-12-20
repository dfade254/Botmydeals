import json, os, pathlib, sys
# python3 build.py --course ../courses/hic-001.json out.html   builds a demo page that opens on that course.
d = pathlib.Path(__file__).parent
data = (d / "avatar.json").read_text().replace("<", "\\u003c")
# Pre-recorded narration (prerecord_narration.py) is listed inside the page, so no extra request.
man = d / "narration" / "manifest.json"
narr = json.dumps(json.loads(man.read_text())) if man.exists() else '{"lines":[]}'
html = (d / "index.template.html").read_text().replace("/*AVATAR*/", data).replace("/*NARRATION*/", narr.replace("<", "\\u003c")).replace("/*SERVER*/", "null")
out = d / "index.html"
if len(sys.argv) == 4 and sys.argv[1] == "--course":
    src = pathlib.Path(sys.argv[2]); c = json.loads(src.read_text())
    demo = {"id": src.stem, "type": c["type"], "bot": c["bot"]}
    if os.environ.get("NEXT_URL") is not None:           # a demo links to the next course's demo
        demo["bot"]["next_url"] = os.environ["NEXT_URL"]
    host = d / "avatars" / f"{c['bot'].get('avatar', '')}.json"            # the course's host, if it's in the library
    if host.exists():
        html = html.replace(data, host.read_text().replace("<", "\\u003c"), 1)
    html = html.replace("/*DEMO*/null", json.dumps(demo, ensure_ascii=False).replace("<", "\\u003c"))
    out = pathlib.Path(sys.argv[3])
out.write_text(html)
print(out.name, out.stat().st_size // 1024, "KB", "| recorded lines:", len(json.loads(narr)["lines"]))
