"""Owner's portrait → the browser face (mesh, motion fields, photo), made once per upload."""
from __future__ import annotations

import base64
import json

import cv2
import numpy as np

from . import config


def path(slug: str):
    return config.DATA / "avatars" / f"{slug}.json"


def build(image_bytes: bytes, slug: str, size: int = 512) -> None:
    """Raises ValueError if the image can't be read or has no usable face."""
    from avatar_engine import face as F
    from avatar_engine.face import build_avatar
    from avatar_engine.renderer import WarpRenderer

    img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("That file isn't an image we can read (use JPG or PNG).")
    try:
        av = build_avatar(img, out_size=size)
    except Exception as e:                                  # no face, several faces, too small...
        raise ValueError(f"No clear face found in that photo ({e}). Use a front-facing, well-lit head-and-shoulders photo.")
    pr = WarpRenderer()._prepare(av)
    p = av.landmarks
    li = F.LIPS_LOWER_OUTER[3:8]
    lip = av.image[np.round(p[li, 1]).astype(int), np.round(p[li, 0]).astype(int)].mean(axis=0)[::-1]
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
    path(slug).parent.mkdir(parents=True, exist_ok=True)
    path(slug).write_text(json.dumps(out, separators=(",", ":")))
