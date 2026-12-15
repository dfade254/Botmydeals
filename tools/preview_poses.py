"""Dev tool: render a strip of fixed mouth poses for a photo, for eyeballing the warp.

    python tools/preview_poses.py face.jpg poses.png
Columns: original, rest, half open, open, open+spread ("ee"), open+round ("oo"), blink.
"""
import sys

import cv2
import numpy as np

sys.path.insert(0, __file__.rsplit("/tools/", 1)[0])
from avatar_engine import face as F  # noqa: E402
from avatar_engine.audio import MouthShape  # noqa: E402
from avatar_engine.face import build_avatar  # noqa: E402
from avatar_engine.renderer import WarpRenderer  # noqa: E402

av = build_avatar(cv2.imread(sys.argv[1]))
r = WarpRenderer()
poses = [(0, 0, 0.5), (0.5, 0, 0.5), (1, 0, 0.5), (0.7, 1, 0.5), (0.7, -1, 0.5), (0, 0, r._next_blink + 0.1)]
frames = [av.image] + [r.render(av, MouthShape(o, w, 0), t) for o, w, t in poses]
p = av.landmarks
cy, h = int(p[F.CHIN, 1] - 0.45 * av.face_height), int(0.75 * av.face_height)
cx, w = int(p[F.CHIN, 0]), int(0.9 * av.face_height)
crop = lambda im: im[max(cy - h // 2, 0):cy + h // 2, max(cx - w // 2, 0):cx + w // 2]
cv2.imwrite(sys.argv[2], np.hstack([crop(f) for f in frames]))
print("rest frame max pixel change:", int(np.abs(frames[1].astype(int) - av.image).max()))
