# Avatar Engine

Real-time talking avatars from a single photo. Send speech audio in and get lip-synced
video frames out, streamed over a WebSocket. This is the same job a service like Simli does.

This is **version 0.2: a CPU baseline with phoneme-driven lip sync**. It works end to end and runs faster than real time
on 4 CPU cores (≈35 fps at 512×512, where 25 fps is needed). Its quality comes from
geometry and shading, not from a neural network. The architecture is built so that a GPU
model can replace the renderer without touching anything else.

## Bot Builder

The full product (sales, course and webinar bots with create, talk, edit and admin pages) is in
[`botbuilder/`](botbuilder/README.md). Run: `uvicorn botbuilder.app:app`.

## DispoHype deal agent

Voice posting for dispensaries on DispoHype (Bubble): staff say a deal, the agent drafts it and posts it.
See [`dealagent/`](dealagent/README.md) and the Bubble wiring guide [`dealagent/BUBBLE_SETUP.md`](dealagent/BUBBLE_SETUP.md).

## How it works

```
photo ──► face.py ──► Avatar (cropped image + 478 landmarks + triangle mesh)
                                   │
audio (16 kHz PCM) ──► audio.py ───┤ loudness, spectrum
viseme timings ────► visemes.py ───┤ mouth shape per 40 ms frame
  (from TTS, word timestamps,      │   (open, width, press, tuck, teeth)
   Azure viseme IDs, or tts.py)    │
                         renderer.py ──► frame          (Renderer interface: swap for a GPU model)
                                   │
                server.py: WebSocket ──► uint32 frame index + JPEG
```

- **face.py**: MediaPipe Face Landmarker finds 478 landmarks. The face is cropped to a
  square, then the landmarks plus fixed anchors (frame border, a ring under the chin) are
  triangulated. The iris points stay out of the mesh so the eyelids can close over them.
- **visemes.py**: the main way to drive the mouth. There are 16 visemes: sil PP FF TH DD
  kk CH SS nn RR aa E I O U, plus @ (schwa).
  - **Coarticulation:** each frame blends the visemes around it, weighted by their
    overlap with a 30 ms Gaussian window and by a per-viseme dominance.
  - **Dominance:** p/b/m and f/v are dominant, so even a 40 ms /b/ between two open
    vowels closes the lips.
  - **Adapters**, for every kind of timing a TTS service might give you:
    - `from_espeak`: espeak phoneme events.
    - `from_words`: word timestamps. The text is converted to phonemes, which are
      spread across each word's span.
    - `from_azure`: Azure viseme IDs 0–21.
- **tts.py**: reference TTS. libespeak-ng through ctypes, with exact phoneme timings.
  It sounds robotic; it's there to show the integration end to end.
- **audio.py**: the fallback when there are no timings, such as the microphone. One
  feature vector per 640 samples (25 fps).
  - **Openness:** loudness against an adaptive noise floor and peak.
  - **Width:** the balance of energy between the "ee" and "oo" frequency ranges,
    measured against a running average for the current voice.
  - When visemes are present, loudness still scales the opening, so emphasis shows.
- **renderer.py** (`WarpRenderer`):
  - Motion is a set of smooth **displacement fields** computed once per avatar:
    opening, width, rounding, press, tuck, and blink. A frame is
    `rest + Σ control·field`, then the triangles that moved are warped.
  - **Press** closes an open-mouthed photo by bringing the inner lips together. Neither
    press nor tuck ever moves a point past the mouth line, so the mesh can't fold.
  - The mouth opening is filled with a shaded cavity. Teeth from the photo move with
    the upper lip; otherwise a synthetic band of upper teeth is drawn, sized by the
    viseme.
  - A closed mouth renders pixel-identical to the photo.
- **engine.py**: `AvatarSession`. Push audio (and optional visemes), get frames.
  Also does offline MP4 rendering.
- **server.py**: REST and WebSocket API. A consent flag is required to create an avatar.
  Frames stream back in two-frame slices as they're rendered.
- **web/index.html**: test client.
  - Type text for the built-in voice (visemes on or off, for comparison), play an audio
    file, or talk into the microphone.
  - Silence is streamed while idle, so the avatar keeps blinking.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./scripts/download_models.sh
# Linux servers may also need: apt-get install libegl1 libgles2 espeak-ng

# Offline: photo + audio → MP4 (mouth from audio analysis)
python -m avatar_engine.cli face.jpg speech.wav out.mp4
# Offline: photo + text → MP4 (built-in TTS, mouth from phoneme visemes)
python -m avatar_engine.cli face.jpg --say "Bob made five pies" out.mp4

# Live: server + browser client at http://localhost:8000
uvicorn avatar_engine.server:app --port 8000

# Tests (face-dependent tests need a photo you have rights to)
AVATAR_TEST_FACE=face.jpg pytest -q
# Pose strip for eyeballing changes to the warp:
python tools/preview_poses.py face.jpg poses.png
```

**Best input:** a front-facing, well-lit photo with a closed, neutral mouth, and the face
at least ~400 px tall, about 1024 px or more for the whole image. Use `--size 768` (CLI)
for sharper output from good photos. AI image generators work well with a prompt like:
*"Head-and-shoulders portrait photo of [character], facing the camera directly, neutral
relaxed expression, mouth closed, soft even studio lighting, plain background, 1024×1024"*.
Check the generator's terms for commercial use. The API returns warnings when a photo falls short of this.

## Streaming protocol

| | |
|---|---|
| `POST /avatars` | multipart `image`, `consent=true` → `{"id", "size", "warnings"}` |
| `GET /avatars/{id}.jpg` | the cropped avatar image |
| `POST /tts` | `{"text"}` → `{"sample_rate": 16000, "audio": base64 PCM16, "visemes": [[start, end, "PP"], …]}` |
| `WS /ws/{id}` | **send binary:** PCM16 LE, mono, 16 kHz, any chunk size. **Send text:** a timing message (below). **Receive:** `uint32 LE frame index` + JPEG |

Frame *i* covers audio samples `[i·640, (i+1)·640)`. To stay in sync, show frame *i* when
your playback clock is *i*/25 s past the first sample you sent.

**Timing messages** are optional and improve the lips a lot. Send them **before** the
audio they describe. Times are in seconds from `offset`, a sample position on the audio
you send; it defaults to the next sample you send.

```json
{"type": "visemes", "segments": [[0.00, 0.06, "PP"], [0.06, 0.21, "aa"]]}
{"type": "words",   "words":    [[0.00, 0.38, "hello"], [0.42, 0.80, "world"]]}
{"type": "azure",   "events":   [[0.00, 21], [0.05, 2]], "total": 0.8}
```

**Connecting a production TTS:**
- If it gives viseme or phoneme events, send `visemes` (map them to the names above)
  or `azure`.
- If it gives word or character timestamps, send `words`. ElevenLabs, Cartesia and
  others return these alongside the audio.

## Known limits

- It's a 2D warp: no head motion or turning, and teeth and tongue are approximate. Large
  openings look stretched.
- Without timing data (the microphone, or a TTS with no timestamps), the mouth comes from
  loudness and spectrum alone. p/b/m closures are then only as good as the gaps in
  the audio.
- On a photo that shows teeth, closures make the lips look thinner than in life.
- Glasses: during a blink, lens glare just above the eyelid smears slightly. A 2D warp
  can't separate the lens from the skin behind it.
- Visible wrinkles and other skin texture don't change as the face moves.

## Roadmap

1. ~~Phoneme/viseme features~~ ✔ (timings from TTS: visemes, word timestamps, Azure IDs).
2. **Phonemes from audio alone.** A small streaming phoneme recognizer, so the microphone
   and arbitrary audio also get visemes.
3. **Transport.** Move to WebRTC (for example LiveKit or aiortc) with H.264, carrying
   audio and video together and paced by the server, instead of JPEG over WebSocket.
   This matters on lossy mobile networks and when the server should play the audio.
4. **Natural idle motion.** Head sway, brow motion and saccades. This needs head
   compositing over the background.
5. **Neural renderer (the quality jump).**
   - Implement `Renderer.render` with a GPU talking-head model. The viseme track is a
     useful extra input for these models too.
   - **Check every model's license and weights before commercial use.**
6. **Scale.** Worker processes per N sessions, a session router, and autoscaling.
7. **Trust and safety.**
   - Verified consent: liveness and a match between the uploader and the face.
   - Watermarks on generated video.
   - Blocking public figures.
   - Rate limits and audit logs.
