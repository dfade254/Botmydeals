"""Run with:  AVATAR_TEST_FACE=path/to/face.jpg pytest -q

Tests that need a face photo are skipped when AVATAR_TEST_FACE is not set.
Use a photo you have the right to use (your own, or a generated face).
"""
import os
import struct

import cv2
import numpy as np
import pytest

from avatar_engine import face as F
from avatar_engine.audio import SAMPLE_RATE, SAMPLES_PER_FRAME, AudioFeatureExtractor, MouthShape
from avatar_engine.engine import AvatarSession

FACE = os.environ.get("AVATAR_TEST_FACE")
needs_face = pytest.mark.skipif(not FACE, reason="set AVATAR_TEST_FACE to a face photo")


def vowel(f1, f2, seconds=0.6, f0=120):
    """Crude formant-synthesised vowel: a glottal pulse train through two resonances."""
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    x = np.zeros_like(t)
    for h in range(1, 40):
        f = h * f0
        amp = 1 / h * (np.exp(-((f - f1) / 90) ** 2) + 0.7 * np.exp(-((f - f2) / 120) ** 2) + 0.02)
        x += amp * np.sin(2 * np.pi * f * t)
    return (0.3 * x / np.abs(x).max()).astype(np.float32)


def run(extractor, audio):
    return [extractor.push(audio[i:i + SAMPLES_PER_FRAME]) for i in range(0, len(audio), SAMPLES_PER_FRAME)]


def test_silence_keeps_mouth_closed():
    out = run(AudioFeatureExtractor(), np.zeros(SAMPLE_RATE, np.float32))
    assert max(m.open for m in out) < 0.01


def test_speech_opens_then_closes():
    fe = AudioFeatureExtractor()
    run(fe, np.random.default_rng(0).normal(0, 1e-3, SAMPLE_RATE).astype(np.float32))  # room noise
    loud = run(fe, vowel(700, 1200))
    quiet = run(fe, np.zeros(SAMPLE_RATE // 2, np.float32))
    assert max(m.open for m in loud) > 0.5
    assert quiet[-1].open < 0.05


def test_ee_is_wider_than_oo():
    """Within one voice, spread vowels read wider than rounded ones."""
    fe = AudioFeatureExtractor()
    run(fe, np.concatenate([vowel(700, 1200), vowel(300, 2300), vowel(320, 800)] * 4))  # learn the voice
    ee = run(fe, vowel(300, 2300))[-8:]
    oo = run(fe, vowel(320, 800))[-8:]
    assert np.mean([m.width for m in ee]) > 0.3
    assert np.mean([m.width for m in oo]) < -0.3


@pytest.fixture(scope="module")
def avatar():
    img = cv2.imread(FACE)
    assert img is not None, FACE
    return F.build_avatar(img)


def _signed_area(P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    return (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])


@needs_face
def test_rest_frame_is_the_photo(avatar):
    from avatar_engine.renderer import WarpRenderer

    frame = WarpRenderer().render(avatar, MouthShape(), 0.0)
    assert np.array_equal(frame, avatar.image)


POSES = {"open": MouthShape(1, 0), "spread": MouthShape(1, 1), "round": MouthShape(1, -1),
         "blink": MouthShape(), **{f"viseme_{k}": MouthShape(v.open, v.width, 0, v.press, v.tuck, v.teeth)
                                   for k, v in __import__("avatar_engine.visemes", fromlist=["VISEMES"]).VISEMES.items()}}


@needs_face
@pytest.mark.parametrize("pose", list(POSES))
def test_mesh_does_not_fold(avatar, pose):
    """No triangle may turn inside out. (Slivers, and gap triangles collapsing to
    zero area when the lips close, are fine.)"""
    from avatar_engine.renderer import WarpRenderer

    r = WarpRenderer()
    t = r._next_blink + 0.1 if pose == "blink" else 0.0
    dst = r.deform(avatar, POSES[pose], t)
    T = avatar.triangles
    a0, a1 = _signed_area(avatar.landmarks, T), _signed_area(dst, T)
    flipped = (np.sign(a0) != np.sign(a1)) & (np.abs(a0) > 5) & (np.abs(a1) > 2)
    # Triangles whose centre ends up inside the mouth opening are painted over
    # by the mouth interior, so a flip there can't be seen.
    inner = dst[F.LIPS_UPPER_INNER + F.LIPS_LOWER_INNER[::-1][1:-1]].astype(np.float32)
    centres = dst[T].mean(axis=1)
    hidden = np.array([cv2.pointPolygonTest(inner, (float(cx), float(cy)), True) > -2 for cx, cy in centres])
    assert (flipped & ~hidden).sum() == 0


@needs_face
def test_session_emits_one_frame_per_40ms(avatar):
    s = AvatarSession(avatar)
    frames = s.push_audio(vowel(700, 1200, seconds=1.0))
    assert [i for i, _ in frames] == list(range(25))
    assert frames[0][1].shape == avatar.image.shape
    assert any(not np.array_equal(f, avatar.image) for _, f in frames)


@needs_face
def test_websocket_roundtrip(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from avatar_engine import server

    monkeypatch.setattr(server, "DATA_DIR", str(tmp_path))
    client = TestClient(server.app)
    with open(FACE, "rb") as fh:
        photo = fh.read()
    r = client.post("/avatars", files={"image": ("f.jpg", photo)})
    assert r.status_code == 400  # consent is required
    r = client.post("/avatars", files={"image": ("f.jpg", photo)}, data={"consent": "true"})
    assert r.status_code == 200, r.text
    avatar_id = r.json()["id"]
    assert client.get(f"/avatars/{avatar_id}.jpg").status_code == 200

    pcm = (vowel(700, 1200, seconds=0.4) * 32767).astype("<i2").tobytes()
    with client.websocket_connect(f"/ws/{avatar_id}") as ws:
        ws.send_bytes(pcm[:1001])      # odd split: a sample straddles two messages
        ws.send_bytes(pcm[1001:])
        got = [ws.receive_bytes() for _ in range(10)]
    idx = [struct.unpack("<I", g[:4])[0] for g in got]
    assert idx == list(range(10))
    img = cv2.imdecode(np.frombuffer(got[5][4:], np.uint8), cv2.IMREAD_COLOR)
    assert img.shape == (512, 512, 3)


# ---- visemes -------------------------------------------------------------

def test_espeak_phonemes_map_to_visemes():
    from avatar_engine.visemes import espeak_to_visemes

    assert espeak_to_visemes("b") == "PP" and espeak_to_visemes("m") == "PP"
    assert espeak_to_visemes("f") == "FF" and espeak_to_visemes("v") == "FF"
    assert espeak_to_visemes("aI") == ("aa", "I")
    assert espeak_to_visemes("_:") == "sil"
    assert espeak_to_visemes("u:") == "U"


def test_short_closure_between_vowels_still_closes():
    """A 40 ms /b/ between two open vowels must close the lips (dominance)."""
    from avatar_engine.visemes import VisemeTrack

    tr = VisemeTrack()
    tr.add(0, [(0.0, 0.3, "aa"), (0.3, 0.34, "PP"), (0.34, 0.7, "aa")])
    mid = tr.shape_at(int(0.32 * SAMPLE_RATE))
    assert mid.press > 0.6 and mid.open * (1 - mid.press) < 0.15
    vowel_ = tr.shape_at(int(0.12 * SAMPLE_RATE))
    assert vowel_.open > 0.8 and vowel_.press < 0.05


def test_tts_gives_aligned_phonemes():
    from avatar_engine.tts import synthesize
    from avatar_engine.visemes import from_espeak

    sp = synthesize("Bob")
    vis = [v for _, _, v in from_espeak(sp.phonemes)]
    assert vis.count("PP") == 2
    assert sp.phonemes[-1][1] <= len(sp.audio) / SAMPLE_RATE + 0.05


def test_word_timestamps_to_visemes():
    from avatar_engine.visemes import from_words

    segs = from_words([(0.0, 0.4, "maybe"), (0.5, 0.9, "five")])
    assert segs[0][2] == "PP" and segs[0][0] == 0.0
    assert any(v == "FF" and s >= 0.5 for s, _, v in segs)
    assert abs(segs[-1][1] - 0.9) < 1e-6


def test_azure_viseme_ids():
    from avatar_engine.visemes import from_azure

    segs = from_azure([(0.0, 21), (0.08, 2), (0.3, 0)], total=0.5)
    assert [v for *_, v in segs] == ["PP", "aa", "sil"]


@needs_face
def test_session_uses_visemes_over_audio(avatar):
    """With visemes attached, a /b/ closes the mouth even while audio is loud."""
    s = AvatarSession(avatar)
    s.add_visemes([(0.0, 0.2, "aa"), (0.2, 0.32, "PP"), (0.32, 0.6, "aa")], 0)
    loud = vowel(700, 1200, seconds=0.6)
    shapes = []
    for k in range(15):
        s.frame_index = k     # advance the session clock without rendering
        shapes.append(s.mouth_for(loud[k * SAMPLES_PER_FRAME:(k + 1) * SAMPLES_PER_FRAME]))
    assert max(m.press for m in shapes[5:9]) > 0.8
    assert shapes[2].open > 0.5


@needs_face
def test_server_tts_and_viseme_messages(tmp_path, monkeypatch):
    import base64
    import json

    from fastapi.testclient import TestClient

    from avatar_engine import server

    monkeypatch.setattr(server, "DATA_DIR", str(tmp_path))
    client = TestClient(server.app)
    with open(FACE, "rb") as fh:
        avatar_id = client.post("/avatars", files={"image": ("f.jpg", fh.read())},
                                data={"consent": "true"}).json()["id"]

    r = client.post("/tts", json={"text": "Bob"})
    assert r.status_code == 200
    j = r.json()
    pcm = base64.b64decode(j["audio"])
    assert len(pcm) > 0 and [v for *_, v in j["visemes"]].count("PP") == 2

    n = len(pcm) // 2 // SAMPLES_PER_FRAME
    with client.websocket_connect(f"/ws/{avatar_id}") as ws:
        ws.send_text(json.dumps({"type": "bogus"}))
        assert json.loads(ws.receive_text())["type"] == "error"
        ws.send_text(json.dumps({"type": "visemes", "segments": j["visemes"]}))
        ws.send_bytes(pcm)
        frames = [ws.receive_bytes() for _ in range(n)]
    assert len(frames) == n
