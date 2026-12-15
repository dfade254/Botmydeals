"""Export an avatar (mesh + motion fields + photo) as JSON for the browser renderer.

    python tools/export_web_avatar.py portrait.png out.json [--size 512]
"""
import base64, json, sys
import cv2, numpy as np
from avatar_engine import face as F
from avatar_engine.face import build_avatar
from avatar_engine.renderer import WarpRenderer

src, dst = sys.argv[1], sys.argv[2]
size = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 512
av = build_avatar(cv2.imread(src), out_size=size)
pr = WarpRenderer()._prepare(av)
p = av.landmarks
li = F.LIPS_LOWER_OUTER[3:8]
lip = av.image[np.round(p[li, 1]).astype(int), np.round(p[li, 0]).astype(int)].mean(axis=0)[::-1]  # RGB
ok, jpg = cv2.imencode(".jpg", av.image, [cv2.IMWRITE_JPEG_QUALITY, 90])
r = lambda a: [round(float(v), 2) for v in np.asarray(a).ravel()]
out = {
    "size": size, "H": round(float(av.face_height), 2),
    "points": r(p), "tris": [int(v) for v in av.triangles.ravel()],
    "fields": {k: r(pr[k]) for k in ("open_dy", "round_dy", "press_dy", "tuck_dy", "width_dx", "blink_dy")},
    "upperInner": F.LIPS_UPPER_INNER, "lowerInner": F.LIPS_LOWER_INNER,
    "mouthL": F.MOUTH_LEFT, "mouthR": F.MOUTH_RIGHT, "lip": r(lip),
    "image": "data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode(),
}
json.dump(out, open(dst, "w"), separators=(",", ":"))
print(dst, len(json.dumps(out)) // 1024, "KB", len(p), "points", len(av.triangles), "tris")
