"""Command line: render a talking video from a photo and speech.

    python -m avatar_engine.cli face.jpg speech.wav out.mp4          # audio-driven mouth
    python -m avatar_engine.cli face.jpg --say "Hello there" out.mp4   # built-in TTS + phoneme visemes
"""
from __future__ import annotations

import argparse
import time

import cv2

from .audio import FPS
from .engine import load_audio, render_video
from .face import build_avatar


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("audio", nargs="?", help="audio file (omit when using --say)")
    ap.add_argument("output")
    ap.add_argument("--say", help="speak this text with the built-in TTS, using its phoneme timings")
    ap.add_argument("--audio-only", action="store_true", help="with --say: ignore phonemes (for comparison)")
    ap.add_argument("--size", type=int, default=512, help="output frame size in pixels (square)")
    args = ap.parse_args(argv)

    img = cv2.imread(args.image)
    if img is None:
        ap.error(f"cannot read image {args.image}")
    avatar = build_avatar(img, args.size)
    visemes = None
    if args.say:
        from .tts import synthesize
        from .visemes import from_espeak

        speech = synthesize(args.say)
        audio = speech.audio
        visemes = None if args.audio_only else from_espeak(speech.phonemes)
    elif args.audio:
        audio = load_audio(args.audio)
    else:
        ap.error("give an audio file or --say TEXT")
    t0 = time.perf_counter()
    n = render_video(avatar, audio, args.output, visemes=visemes)
    dt = time.perf_counter() - t0
    print(f"{n} frames ({n / FPS:.1f}s of video) in {dt:.1f}s → {n / dt:.0f} fps; wrote {args.output}")


if __name__ == "__main__":
    main()
