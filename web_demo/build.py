import json, pathlib
d = pathlib.Path(__file__).parent
data = (d / "avatar.json").read_text().replace("<", "\\u003c")
# Pre-recorded narration (prerecord_narration.py) is listed inside the page, so no extra request.
man = d / "narration" / "manifest.json"
narr = json.dumps(json.loads(man.read_text())) if man.exists() else '{"lines":[]}'
html = (d / "index.template.html").read_text().replace("/*AVATAR*/", data).replace("/*NARRATION*/", narr.replace("<", "\\u003c")).replace("/*SERVER*/", "null")
(d / "index.html").write_text(html)
print("index.html", (d / "index.html").stat().st_size // 1024, "KB", "| recorded lines:", len(json.loads(narr)["lines"]))
