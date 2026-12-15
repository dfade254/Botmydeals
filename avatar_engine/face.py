"""Face analysis: find landmarks in a photo and build a reusable Avatar."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import cv2
import numpy as np

MODEL_PATH = os.environ.get(
    "AVATAR_LANDMARK_MODEL",
    os.path.join(os.path.dirname(__file__), "..", "models", "face_landmarker.task"),
)

# MediaPipe face-mesh landmark indices used by the animator.
LIPS_UPPER_OUTER = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
LIPS_LOWER_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
LIPS_UPPER_INNER = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
LIPS_LOWER_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365,
             379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93,
             234, 127, 162, 21, 54, 103, 67, 109]
# (upper-lid point, matching lower-lid point) pairs for blinking.
EYELID_PAIRS = [(246, 7), (161, 163), (160, 144), (159, 145), (158, 153), (157, 154), (173, 155),
                (466, 249), (388, 390), (387, 373), (386, 374), (385, 380), (384, 381), (398, 382)]
LOWER_LIDS = [[33, 7, 163, 144, 145, 153, 154, 155, 133],
              [263, 249, 390, 373, 374, 380, 381, 382, 362]]
IRIS = list(range(468, 478))  # iris points: kept as landmarks, left out of the mesh
# Skin just above each upper-lid point (lid crease); it follows the lid part-way
# so the mesh stretches smoothly instead of folding.
EYELID_CREASE = {246: 247, 161: 30, 160: 29, 159: 27, 158: 28, 157: 56, 173: 190,
                 466: 467, 388: 260, 387: 259, 386: 257, 385: 258, 384: 286, 398: 414}
FOREHEAD, CHIN = 10, 152
MOUTH_LEFT, MOUTH_RIGHT = 61, 291


class NoFaceFound(ValueError):
    pass


_detector = None


def _get_detector():
    global _detector
    if _detector is None:
        from mediapipe.tasks.python import BaseOptions, vision

        opts = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=os.path.abspath(MODEL_PATH)),
            num_faces=1,
        )
        _detector = vision.FaceLandmarker.create_from_options(opts)
        import atexit

        atexit.register(_detector.close)  # avoids a noisy error at interpreter exit
    return _detector


def detect_landmarks(image_bgr: np.ndarray) -> np.ndarray:
    """Return (478, 2) float32 pixel coordinates of the most prominent face."""
    import mediapipe as mp

    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    result = _get_detector().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.face_landmarks:
        raise NoFaceFound("no face found in the image")
    h, w = image_bgr.shape[:2]
    pts = np.array([[p.x * w, p.y * h] for p in result.face_landmarks[0]], dtype=np.float32)
    return pts


@dataclass
class Avatar:
    """A photo prepared for animation: image, landmarks and a fixed triangulation."""

    image: np.ndarray            # BGR, cropped/resized to the output frame
    landmarks: np.ndarray        # (N, 2) points: face landmarks + fixed anchors
    n_face: int                  # how many of `landmarks` are face landmarks
    triangles: np.ndarray        # (T, 3) vertex indices
    face_height: float
    meta: dict = field(default_factory=dict)

    @property
    def size(self) -> tuple[int, int]:
        h, w = self.image.shape[:2]
        return w, h


def _crop_to_face(image: np.ndarray, pts: np.ndarray, out_size: int) -> tuple[np.ndarray, np.ndarray]:
    """Square crop around the face (with headroom), resized to out_size."""
    h, w = image.shape[:2]
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.05 * (y1 - y0)
    side = max(x1 - x0, y1 - y0) * 1.9
    side = min(side, w, h)
    left = int(round(np.clip(cx - side / 2, 0, w - side)))
    top = int(round(np.clip(cy - side / 2, 0, h - side)))
    side = int(side)
    crop = image[top:top + side, left:left + side]
    scale = out_size / side
    crop = cv2.resize(crop, (out_size, out_size), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    return crop, (pts - [left, top]) * scale


def _anchors(w: int, h: int, pts: np.ndarray) -> np.ndarray:
    """Fixed points that pin the warp: image border, plus a ring below the chin
    so jaw movement compresses only the upper neck, not the whole frame."""
    border = []
    for t in np.linspace(0, 1, 6):
        border += [[t * (w - 1), 0], [t * (w - 1), h - 1], [0, t * (h - 1)], [w - 1, t * (h - 1)]]
    face_h = np.linalg.norm(pts[CHIN] - pts[FOREHEAD])
    chin = pts[CHIN]
    ring = [[chin[0] + dx * face_h, chin[1] + 0.28 * face_h] for dx in (-0.45, -0.25, 0, 0.25, 0.45)]
    ring += [[pts[i][0] + (pts[i][0] - chin[0]) * 0.15, pts[i][1] + 0.12 * face_h]
             for i in (172, 136, 150, 149, 176, 148, 377, 400, 378, 379, 365, 397)]
    a = np.clip(np.array(border + ring, dtype=np.float32), 0, [w - 1, h - 1])
    return np.unique(a.round(1), axis=0)


def _delaunay(points: np.ndarray, skip: list[int]) -> np.ndarray:
    from scipy.spatial import Delaunay

    keep = np.setdiff1d(np.arange(len(points)), skip)
    return keep[Delaunay(points[keep]).simplices].astype(np.int32)


def build_avatar(image_bgr: np.ndarray, out_size: int = 512) -> Avatar:
    pts = detect_landmarks(image_bgr)
    img, pts = _crop_to_face(image_bgr, pts, out_size)
    pts = pts.astype(np.float32)
    h, w = img.shape[:2]
    anchors = _anchors(w, h, pts)
    allpts = np.vstack([pts, anchors]).astype(np.float32)
    tris = _delaunay(allpts, IRIS if len(pts) > 468 else [])
    return Avatar(
        image=img,
        landmarks=allpts,
        n_face=len(pts),
        triangles=tris,
        face_height=float(np.linalg.norm(pts[CHIN] - pts[FOREHEAD])),
    )
