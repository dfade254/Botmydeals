"""Renderers turn (avatar, mouth shape, time) into a video frame.

`Renderer` is the seam for future backends: a GPU neural renderer (e.g. a
MuseTalk- or LivePortrait-style model) implements the same `render` method and
the rest of the engine — audio features, streaming, server — stays unchanged.
"""
from __future__ import annotations

from typing import Protocol

import cv2
import numpy as np

from . import face as F
from .audio import MouthShape
from .face import Avatar


class Renderer(Protocol):
    def render(self, avatar: Avatar, mouth: MouthShape, t: float) -> np.ndarray: ...


def _polyline(points: np.ndarray):
    """y(x) along a lip or lid contour (clamped at the ends)."""
    order = np.argsort(points[:, 0])
    xs, ys = points[order, 0], points[order, 1]
    return lambda x: np.interp(x, xs, ys)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(z, -40, 40)))


class WarpRenderer:
    """CPU renderer: moves face landmarks and warps the photo's triangle mesh.

    Motion is described as smooth displacement fields over the whole face (one
    per control: jaw/lips opening, mouth width, blink), computed once per avatar.
    Because every point moves by a smooth function of where it sits, rather than
    by which named landmark it is, neighbouring triangles do not fold over each
    other. A frame is then just `rest + o*open_field + w*width_field + ...`.
    """

    def __init__(self, seed: int = 0):
        self.rng = np.random.default_rng(seed)
        self._next_blink = 1.5
        self._cache: dict[int, dict] = {}

    # ---- precomputation per avatar -------------------------------------
    def _prepare(self, av: Avatar) -> dict:
        key = id(av)
        if key in self._cache:
            return self._cache[key]
        p = av.landmarks
        n = av.n_face
        H = av.face_height
        x, y = p[:n, 0].astype(np.float64), p[:n, 1].astype(np.float64)

        # --- mouth geometry
        up_in, lo_in = _polyline(p[F.LIPS_UPPER_INNER]), _polyline(p[F.LIPS_LOWER_INNER])
        xl, xr = p[F.MOUTH_LEFT, 0], p[F.MOUTH_RIGHT, 0]
        cx, half = (xl + xr) / 2, max((xr - xl) / 2, 1.0)
        mid = (up_in(x) + lo_in(x)) / 2
        out = np.maximum(np.abs(x - cx) - half, 0)            # distance beyond the corners
        inside = np.abs(x - cx) <= half
        tap = np.where(inside, 0.1 + 0.9 * np.cos(np.pi / 2 * np.minimum(np.abs(x - cx) / half, 1)),
                       0.1 * np.exp(-out / (0.08 * H)))
        sharp = 0.6 + 0.04 * H * np.clip(out / (0.1 * H), 0, 1)
        below = _sigmoid((y - mid) / sharp)
        below[F.LIPS_LOWER_INNER] = 1.0
        below[F.LIPS_UPPER_INNER] = 0.0
        below[[F.MOUTH_LEFT, F.MOUTH_RIGHT, 78, 308]] = 0.5
        d = np.abs(y - mid)
        lower_t = max(p[17, 1] - p[14, 1], 2.0)               # lower lip thickness
        upper_t = max(p[13, 1] - p[0, 1], 2.0)

        chin = p[F.CHIN]
        corner_y = (p[F.MOUTH_LEFT, 1] + p[F.MOUTH_RIGHT, 1]) / 2
        face_w = np.ptp(p[F.FACE_OVAL][:, 0])
        u = np.clip((y - corner_y + 0.02 * H) / max(chin[1] - corner_y, 1), 0, 1)
        jaw = (u ** 0.7) * (0.35 + 0.65 * np.exp(-((x - cx) / (0.42 * face_w)) ** 2))
        lip_drop = tap * np.exp(-np.maximum(d - lower_t, 0) / (0.08 * H))
        lip_raise = tap * np.exp(-np.maximum(d - upper_t, 0) / (0.05 * H))

        # Fuller lips need a bigger parting before the opening shows, so the lip
        # part of the opening scales with lip thickness as well as face size.
        part = 0.03 * H + 0.4 * (lower_t + upper_t)
        open_dy = below * (0.06 * H * jaw + part * lip_drop) - (1 - below) * 0.01 * H * lip_raise
        round_dy = below * 0.012 * H * lip_drop
        rel = np.clip((x - cx) / half, -1.3, 1.3) * np.exp(-(out / (0.15 * H)) ** 2)
        width_dx = rel * np.exp(-((y - corner_y) / (0.12 * H)) ** 2) * half

        # Press (p/b/m) and tuck (f/v). Two parts, applied toward the mouth line:
        #  - closing: if the photo's mouth is open, the inner lips travel half the
        #    gap each so they meet (fading out away from the lips);
        #  - rolling: the lips roll inwards and thin, by at most 0.4-0.5 of the
        #    distance that is left after closing.
        # Together a point never moves past the mouth line, so the mesh can't fold.
        span = np.where(inside, 0.3 + 0.7 * np.cos(np.pi / 2 * np.minimum(np.abs(x - cx) / half, 1)),
                        0.3 * np.exp(-(out / (0.04 * H)) ** 2))
        gap = np.maximum(lo_in(x) - up_in(x), 0) * (inside | (out < 0.02 * H))
        g_half = gap / 2
        L = max(0.06 * H, float(gap.max()))
        closing = np.minimum(d, g_half) * np.exp(-np.maximum(d - g_half, 0) / L)

        def roll(dist, thick, k):
            return k * np.minimum(dist, thick) * np.exp(-np.maximum(dist - thick, 0) / (0.04 * H)) * span

        # Upper side moves down, lower side moves up (blended smoothly by `below`).
        press_dy = ((1 - below) * (closing + roll(d - closing, upper_t, 0.4))
                    - below * (closing + roll(d - closing, lower_t, 0.4)))
        tuck_dy = (-below * (0.8 * closing + roll(d - 0.8 * closing, lower_t, 0.5))
                   - (1 - below) * 0.012 * H * lip_raise)

        # --- blink: upper lid travels down to the lower lid, skin above follows
        blink_dy = np.zeros(n)
        uppers = [u_ for u_, _ in F.EYELID_PAIRS]
        for lower in F.LOWER_LIDS:
            ex = p[lower, 0]
            lid_idx = [i for i in uppers if ex.min() <= p[i, 0] <= ex.max()]
            corners = [lower[0], lower[-1]]
            top = _polyline(p[lid_idx + corners])
            bot = _polyline(p[lower])
            gap = np.maximum(bot(x) - top(x), 0) * ((x > ex.min()) & (x < ex.max()))
            # Skin above the lid barely follows: movement only shrinks going up,
            # so the mesh can't fold, and glasses or brows above the eye stay put.
            k = 0.25 * float(gap.max()) + 1
            above = top(x) - y
            w_ = np.where(above >= -0.5, np.exp(-np.maximum(above, 0) / k), 0.0)
            w_[lower] = 0.0
            # Fade out toward the eye corners, which stay fixed.
            ew = float(ex.max() - ex.min())
            corner = np.clip(np.minimum(x - ex.min(), ex.max() - x) / (0.2 * ew), 0, 1)
            blink_dy += 0.85 * gap * w_ * corner ** 1.5

        def full(v):
            f = np.zeros(len(p), dtype=np.float32)
            f[:n] = v
            return f

        fields = dict(open_dy=full(open_dy), round_dy=full(round_dy),
                      press_dy=full(press_dy), tuck_dy=full(tuck_dy),
                      width_dx=full(width_dx), blink_dy=full(blink_dy))
        moving = np.zeros(len(p), bool)
        for f in fields.values():
            moving |= np.abs(f) > 0.05
        prep = dict(fields, active=av.triangles[moving[av.triangles].any(axis=1)])
        self._cache[key] = prep
        return prep

    # ---- motion --------------------------------------------------------
    def _blink(self, t: float) -> float:
        if t > self._next_blink + 0.25:
            self._next_blink = t + float(self.rng.uniform(2.0, 5.0))
        dt = t - self._next_blink
        if 0 <= dt <= 0.2:
            return float(np.sin(np.pi * dt / 0.2))
        return 0.0

    def deform(self, av: Avatar, mouth: MouthShape, t: float) -> np.ndarray:
        pr = self._prepare(av)
        o = float(np.clip(mouth.open, 0, 1))
        w = float(np.clip(mouth.width, -1, 1))
        dst = av.landmarks.copy()
        # Spread ("ee") pulls the corners out; rounding ("oo") pulls them in and
        # pushes the lower lip forward, which reads as a taller opening.
        dst[:, 0] += pr["width_dx"] * w * (0.16 if w > 0 else 0.22)
        press = float(np.clip(mouth.press, 0, 1))
        tuck = float(np.clip(mouth.tuck, 0, 1))
        o *= 1 - press  # a closure wins over any opening blended in from neighbours
        dst[:, 1] += pr["open_dy"] * o + pr["round_dy"] * max(-w, 0) * o
        dst[:, 1] += pr["press_dy"] * press + pr["tuck_dy"] * tuck
        b = self._blink(t)
        if b > 0:
            dst[:, 1] += pr["blink_dy"] * b
        return dst

    # ---- rasterising ---------------------------------------------------
    @staticmethod
    def _warp_triangles(src_img, out, src_pts, dst_pts, tris):
        h, w = out.shape[:2]
        for tri in tris:
            s = src_pts[tri]
            d = dst_pts[tri]
            if np.allclose(s, d, atol=0.05):
                continue
            x, y, bw, bh = cv2.boundingRect(d.astype(np.float32))
            x0, y0 = max(x, 0), max(y, 0)
            x1, y1 = min(x + bw, w), min(y + bh, h)
            if x1 <= x0 or y1 <= y0:
                continue
            sx, sy, sw, sh = cv2.boundingRect(s.astype(np.float32))
            sx0, sy0 = max(sx - 1, 0), max(sy - 1, 0)
            sx1, sy1 = min(sx + sw + 1, w), min(sy + sh + 1, h)
            patch = src_img[sy0:sy1, sx0:sx1]
            M = cv2.getAffineTransform((s - [sx0, sy0]).astype(np.float32), (d - [x0, y0]).astype(np.float32))
            warped = cv2.warpAffine(patch, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                                    borderMode=cv2.BORDER_REFLECT_101)
            mask = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
            cv2.fillConvexPoly(mask, np.round(d - [x0, y0]).astype(np.int32), 255, lineType=cv2.LINE_8)
            roi = out[y0:y1, x0:x1]
            np.copyto(roi, warped, where=mask[..., None] > 0)

    def _mouth_interior(self, img: np.ndarray, av: Avatar, dst: np.ndarray, mouth: MouthShape):
        """Fill the opening between the lips.

        Upper teeth are fixed to the skull, so whatever the photo shows between
        the lips (teeth, if any) moves with the upper lip; the new gap that the
        jaw opens below it is filled with a shaded cavity. When the photo's
        mouth is closed, a soft band of synthetic upper teeth is drawn instead.
        """
        src = av.landmarks
        H = av.face_height
        inner_idx = F.LIPS_UPPER_INNER + F.LIPS_LOWER_INNER[::-1][1:-1]
        inner = dst[inner_idx]
        gap = float(np.max(dst[F.LIPS_LOWER_INNER, 1] - dst[F.LIPS_UPPER_INNER, 1]))
        if gap < 1.0:
            return
        x, y, w, h = cv2.boundingRect(np.round(inner).astype(np.int32))
        sx, sy, sw, sh = cv2.boundingRect(np.round(src[inner_idx]).astype(np.int32))
        pad = 3
        x0, y0 = max(min(x, sx) - pad, 0), max(min(y, sy) - pad, 0)
        x1 = min(max(x + w, sx + sw) + pad, img.shape[1])
        y1 = min(max(y + h, sy + sh) + pad, img.shape[0])
        rh, rw = y1 - y0, x1 - x0

        def poly_mask(pts):
            m = np.zeros((rh, rw), dtype=np.uint8)
            cv2.fillPoly(m, [np.round((pts - [x0, y0]) * 4).astype(np.int32)], 255, lineType=cv2.LINE_AA, shift=2)
            return m

        mask = cv2.GaussianBlur(poly_mask(inner), (3, 3), 0).astype(np.float32)[..., None] / 255

        # Cavity: a dark version of the lip colour, slightly lighter low down (tongue).
        li = F.LIPS_LOWER_OUTER[3:8]
        lip = av.image[np.clip(np.round(src[li, 1]).astype(int), 0, img.shape[0] - 1),
                       np.clip(np.round(src[li, 0]).astype(int), 0, img.shape[1] - 1)].mean(axis=0)
        yy = np.linspace(0, 1, rh, dtype=np.float32)[:, None, None]
        cavity = np.broadcast_to((lip * 0.2 + 6) * (0.6 + 0.9 * yy ** 2), (rh, rw, 3)).copy()
        # Tongue: a dim, lip-tinted mound in the lower part of the opening.
        low_y = np.interp(np.arange(x0, x1), dst[F.LIPS_LOWER_INNER, 0], dst[F.LIPS_LOWER_INNER, 1])
        rows_ = np.arange(y0, y1, dtype=np.float32)[:, None]
        tongue_top = low_y[None, :] - 0.45 * gap
        tongue = np.clip((rows_ - tongue_top) / max(0.25 * gap, 1.0), 0, 1)[..., None] * 0.8
        cavity = cavity * (1 - tongue) + (lip * 0.42 + 4) * tongue

        # Synthetic upper teeth, faded out when the photo already shows a gap.
        src_gap = float(np.max(src[F.LIPS_LOWER_INNER, 1] - src[F.LIPS_UPPER_INNER, 1]))
        synth = float(np.clip(1 - src_gap / (0.015 * H), 0, 1))
        if synth > 0:
            teeth_h = min(gap * float(np.clip(mouth.teeth, 0, 1)), 0.03 * H)
            upper_y = np.interp(np.arange(x0, x1), dst[F.LIPS_UPPER_INNER, 0], dst[F.LIPS_UPPER_INNER, 1])
            rows = np.arange(y0, y1, dtype=np.float32)[:, None]
            depth = (rows - upper_y[None, :]) / max(teeth_h, 1.0)    # 0 at the lip, 1 at the tooth edge
            tband = np.clip((upper_y[None, :] + teeth_h - rows) / 1.5, 0, 1)
            cx = (dst[F.MOUTH_LEFT, 0] + dst[F.MOUTH_RIGHT, 0]) / 2
            half = max((dst[F.MOUTH_RIGHT, 0] - dst[F.MOUTH_LEFT, 0]) / 2, 1)
            u = (np.arange(x0, x1) - cx) / half                      # -1 … 1 across the mouth
            tside = np.clip(1.1 - np.abs(u) ** 2, 0, 1)[None, :]
            amt = (tband * tside)[..., None] * 0.9 * synth * float(np.clip((gap - 2) / 6, 0, 1))
            # Shading: front teeth brightest, darker toward the corners (they turn
            # away), a shadow under the upper lip, faint gaps between teeth.
            shade = (0.62 + 0.38 * np.cos(np.clip(u, -1, 1) * np.pi / 2) ** 0.7)[None, :]
            shade = shade * (0.8 + 0.2 * np.clip(depth * 3, 0, 1))
            tooth_w = half / 3.6
            seams = 1 - 0.12 * np.exp(-((((np.arange(x0, x1) - cx) / tooth_w + 0.5) % 1) - 0.5) ** 2 / 0.004)[None, :]
            base = 0.85 * np.array([222, 230, 236], np.float32) + 0.15 * lip     # pick up the face's tint
            teeth_col = base * (shade * seams)[..., None]
            cavity = cavity * (1 - amt) + teeth_col * amt

        # The photo's own mouth interior, carried down with the upper lip.
        if src_gap > 1.0:
            dy = float(np.mean(dst[F.LIPS_UPPER_INNER, 1] - src[F.LIPS_UPPER_INNER, 1]))
            dx = float(np.mean(dst[F.LIPS_UPPER_INNER, 0] - src[F.LIPS_UPPER_INNER, 0]))
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            orig = cv2.warpAffine(av.image[y0:y1, x0:x1], M, (rw, rh), borderMode=cv2.BORDER_REFLECT_101)
            omask = cv2.warpAffine(poly_mask(src[inner_idx]), M, (rw, rh))
            omask = cv2.GaussianBlur(omask, (5, 5), 0).astype(np.float32)[..., None] / 255
            cavity = cavity * (1 - omask) + orig.astype(np.float32) * omask

        # Fade in over the first couple of pixels of opening so a closed mouth
        # renders exactly as the photo.
        opened = float(np.max(dst[F.LIPS_LOWER_INNER, 1] - src[F.LIPS_LOWER_INNER, 1]))
        mask = mask * float(np.clip(opened / 2.0, 0, 1))
        roi = img[y0:y1, x0:x1].astype(np.float32)
        img[y0:y1, x0:x1] = np.clip(roi * (1 - mask) + cavity * mask, 0, 255).astype(np.uint8)

    def render(self, avatar: Avatar, mouth: MouthShape, t: float) -> np.ndarray:
        pr = self._prepare(avatar)
        dst = self.deform(avatar, mouth, t)
        out = avatar.image.copy()
        self._warp_triangles(avatar.image, out, avatar.landmarks, dst, pr["active"])
        self._mouth_interior(out, avatar, dst, mouth)
        return out
