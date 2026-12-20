"""Add a host to the avatar library that bot owners pick from.

    python tools/add_avatar.py photo.jpg --id ava --name Ava --voice female [--size 512]
    python tools/add_avatar.py --remove ava

Writes web_demo/avatars/<id>.json (the same format as web_demo/avatar.json) and lists it in
web_demo/avatars/index.json with a small thumbnail. Use photos you have the right to use:
a face that looks straight at the camera, evenly lit, with the mouth closed.
"""
import argparse, base64, json, pathlib, re, subprocess, sys
import cv2, numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB = ROOT / "web_demo" / "avatars"
INDEX = LIB / "index.json"


def load_index():
    return json.loads(INDEX.read_text()) if INDEX.exists() else []


def thumb(avatar_json, px=160):
    data = json.loads(avatar_json.read_text())["image"].split(",", 1)[1]
    im = cv2.imdecode(np.frombuffer(base64.b64decode(data), np.uint8), cv2.IMREAD_COLOR)
    ok, jpg = cv2.imencode(".jpg", cv2.resize(im, (px, px), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return "data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo", nargs="?")
    ap.add_argument("--id")
    ap.add_argument("--name")
    ap.add_argument("--size", default="512")
    ap.add_argument("--voice", choices=["female", "male"], default="female", help="which kind of voice the host speaks with")
    ap.add_argument("--remove")
    a = ap.parse_args()
    LIB.mkdir(parents=True, exist_ok=True)
    idx = load_index()
    if a.remove:
        idx = [e for e in idx if e["id"] != a.remove]
        (LIB / f"{a.remove}.json").unlink(missing_ok=True)
        INDEX.write_text(json.dumps(idx, indent=1))
        print("removed", a.remove); return
    if not (a.photo and a.id and a.name):
        ap.error("give a photo, --id and --name")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", a.id):
        ap.error("--id: lowercase letters, digits and dashes")
    out = LIB / f"{a.id}.json"
    subprocess.run([sys.executable, str(ROOT / "tools" / "export_web_avatar.py"), a.photo, str(out), "--size", a.size],
                   check=True, cwd=ROOT, env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
    av = json.loads(out.read_text()); av["voice"] = a.voice; out.write_text(json.dumps(av))
    idx = [e for e in idx if e["id"] != a.id] + [{"id": a.id, "name": a.name[:40], "voice": a.voice, "thumb": thumb(out)}]
    INDEX.write_text(json.dumps(idx, indent=1))
    print(f"{a.id}: {a.name} added; library has {len(idx)} hosts")


if __name__ == "__main__":
    main()
