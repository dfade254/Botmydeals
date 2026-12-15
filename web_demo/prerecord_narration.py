"""Record every scripted line once, so visitors never cost voice credits for them.

1. Open the page, Host tools > "Download the lines to pre-record"
   (narration-script-<type>.json). Do it for each format you use.
2. Record them:

     export CARTESIA_API_KEY=...         # never commit this
     export CARTESIA_VOICE_ID=...        # the voice to use, from the Cartesia playground
     python3 prerecord_narration.py narration-script-webinar.json narration-script-course.json

   Without a key, `--voice espeak` makes robotic test recordings offline.
3. Ship the `narration/` folder next to index.html. The page loads
   narration/manifest.json and plays a recording for any line that has one; lines
   without one (Claude's answers) use the live voice.

Each line is recorded once ever: a file is named by a hash of its text and voice,
so running this again after editing one slide records only that slide's lines.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

CARTESIA_URL = "https://api.cartesia.ai/tts/bytes"
CARTESIA_VERSION = "2026-03-01"     # pinned; check docs.cartesia.ai before changing it
CARTESIA_MODEL = "sonic-3"


def key(text: str) -> str:
    """Same normalising as the page's recKey()."""
    return re.sub(r"\s+", " ", text).strip()


def cartesia(text: str, voice_id: str, fmt: str) -> bytes:
    api_key = os.environ.get("CARTESIA_API_KEY")
    if not api_key:
        sys.exit("Set CARTESIA_API_KEY (or use --voice espeak for test recordings).")
    output = ({"container": "mp3", "sample_rate": 44100, "bit_rate": 128000} if fmt == "mp3"
              else {"container": "wav", "encoding": "pcm_s16le", "sample_rate": 24000})
    body = json.dumps({"model_id": CARTESIA_MODEL, "transcript": text,
                       "voice": {"mode": "id", "id": voice_id},
                       "output_format": output, "language": "en"}).encode()
    req = urllib.request.Request(CARTESIA_URL, data=body, method="POST", headers={
        "X-API-Key": api_key, "Cartesia-Version": CARTESIA_VERSION, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def espeak(text: str) -> bytes:
    return subprocess.run(["espeak-ng", "-v", "en-us", "-s", "165", "--stdout", text],
                          check=True, capture_output=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scripts", nargs="+", help="narration-script-*.json files from the page")
    ap.add_argument("--voice", default="cartesia", choices=["cartesia", "espeak"])
    ap.add_argument("--voice-id", default=os.environ.get("CARTESIA_VOICE_ID", ""))
    ap.add_argument("--format", default="mp3", choices=["mp3", "wav"])
    ap.add_argument("--out", default="narration")
    ap.add_argument("--dry-run", action="store_true", help="count lines and characters, record nothing")
    a = ap.parse_args()
    if a.voice == "cartesia" and not a.voice_id and not a.dry_run:
        sys.exit("Set CARTESIA_VOICE_ID or pass --voice-id.")

    lines: list[str] = []
    for f in a.scripts:
        for t in json.loads(pathlib.Path(f).read_text())["lines"]:
            t = key(str(t))
            if t and t not in lines:
                lines.append(t)

    out = pathlib.Path(a.out); out.mkdir(exist_ok=True)
    man_path = out / "manifest.json"
    manifest = {x["text"]: x["file"] for x in json.loads(man_path.read_text())["lines"]} if man_path.exists() else {}
    ext = "wav" if a.voice == "espeak" else a.format
    voice_tag = "espeak" if a.voice == "espeak" else a.voice_id

    todo = []
    for t in lines:
        name = hashlib.sha1(f"{voice_tag}\n{t}".encode()).hexdigest()[:16] + "." + ext
        if manifest.get(t) == name and (out / name).exists():
            continue
        todo.append((t, name))
    chars = sum(len(t) for t, _ in todo)
    print(f"{len(lines)} lines, {len(todo)} to record ({chars:,} characters"
          f"{f', about ${chars * 49 / 1_250_000:.2f} on the Cartesia Startup plan' if a.voice == 'cartesia' else ''}).")
    if a.dry_run:
        return
    for i, (t, name) in enumerate(todo, 1):
        audio = espeak(t) if a.voice == "espeak" else cartesia(t, a.voice_id, a.format)
        (out / name).write_bytes(audio)
        manifest[t] = name
        print(f"  [{i}/{len(todo)}] {name}  {t[:60]}")
    keep = {t: manifest[t] for t in lines if t in manifest}      # drop lines no longer in any script
    man_path.write_text(json.dumps({"voice": voice_tag, "lines": [{"text": t, "file": f} for t, f in keep.items()]}, indent=1))
    print(f"Wrote {man_path} ({len(keep)} recorded lines).")


if __name__ == "__main__":
    main()
