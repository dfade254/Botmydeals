# Bot Builder: the product, rebuilt on our own avatar engine

Upload one portrait, paste what the bot should know, and share a link. Visitors
talk to a lip-synced AI host by voice or text. It answers from your content, shows
slides, puts your checkout button on screen, saves leads, and tracks lessons.

One Python service replaces Netlify Functions + Blobs + LiveKit + Simli/Anam:

```
 browser (talk page)                         one FastAPI process
 ─────────────────                           ───────────────────────────────────────────
 mic → speech recognition ──text──┐          LiveConversation (per visitor)
 typed message ───────────────────┼──WS────▶   brain.reply()  Claude, streaming + tools
                                  │              │ text deltas
 AudioContext ◀── speech audio ───┤              ▼
 canvas      ◀── JPEG frames ─────┤            SentenceSplitter → voice.synth()  (espeak / your TTS)
 slide/checkout/progress ◀─ ui ───┘              │ audio + viseme timings
                                                 ▼
                                               clock: 25 fps, ~0.6 s ahead of real time
                                               AvatarSession (our CPU engine) → frames
                                             SQLite: bots, conversations, lines, leads, progress
```

## Run it

```bash
pip install -r requirements.txt
bash scripts/download_models.sh                   # MediaPipe face model
sudo apt-get install espeak-ng                    # reference voice

# The bot's brain is Claude. Sign in once:
ant auth login        # or: export ANTHROPIC_API_KEY=...
# Without credentials it runs on an offline keyword responder (fine for demos).

ADMIN_PASSWORD=change-me uvicorn botbuilder.app:app --port 8000
python -m botbuilder.seed path/to/portrait.png    # optional: 3 demo bots
```

Open http://localhost:8000/create, make a bot, and open its talk link.

| Page | What it is |
|---|---|
| `/create` | wizard: type, name, business, about, offer, FAQ, slides or lessons, checkout link, portrait with consent |
| `/talk/<slug>` | visitor page: avatar, voice or text input, transcript, slides, checkout button, lesson ticks |
| `/edit/<slug>#t=<token>` | owner page: usage, settings, portrait, leads, conversation transcripts. The token is shown once; only its hash is stored, and it sits after `#` so it never reaches server logs |
| `/admin` | every bot with plan, minutes, conversations and leads (`ADMIN_PASSWORD`) |

## How a turn works

1. The visitor speaks (browser speech recognition) or types. The page sends
   `{"type":"user","text":…, "at": <sample it is playing>}`.
2. If the bot was talking, the server cuts just past what the visitor has heard:
   it rewinds the avatar to that frame, drops the unheard audio and tells the page
   to drop it too. That is barge-in, and it is frame-exact.
3. `ClaudeBrain` streams a reply (`claude-opus-5-5`, effort `low` for short
   time-to-first-word, prompt-cached system prompt). Text is cut into sentences
   as it streams, so the first sentence is speaking while the rest is generated.
4. Each sentence goes to TTS, which returns audio and viseme timings, and is queued on the server
   clock. Tool calls (`show_slide`, `show_checkout_link`, `save_lead`,
   `mark_lesson_complete`) become UI events stamped with the sample where they
   should appear, so a slide shows up exactly when the bot starts talking about it.
5. The page plays audio chunk *p* at `anchor + p/16000` and draws the frame for
   its current sample. Lips stay in sync whatever the network does.

The three products share all of this. A sales bot, a course bot and a webinar bot
differ only in `prompts.py`: their instructions and their tool lists.

## Safety and trust, built in

- Every bot says it is an AI, both in the prompt and on screen, and never claims to be a real person.
- Portrait upload requires a consent checkbox, enforced server-side.
- Facts come only from the owner's content; there is a "no invented prices or deadlines" rule.
- URLs are never read aloud. Links are shown as buttons, and only https checkout links are accepted.
- Tool inputs are validated before use. With eager input streaming the API does not validate them.
- If Claude declines a request, server-side fallback retries it on Anthropic's
  recommended fallback model in the same call (`fallbacks: "default"`). If the whole chain declines, the bot says a polite line.
- Limits: monthly minutes per plan, 20-minute cap per conversation, 3 live sessions
  per IP, 10 bot creations per IP per hour, 500-character messages.

## Mapping from the current stack

| Today | Here |
|---|---|
| Netlify sites + Functions | one FastAPI app (`app.py`) |
| Netlify Blobs | SQLite (`db.py`). All queries live in one file, so moving to Postgres is a small job |
| LiveKit agent worker | `LiveConversation` (`live.py`), one task per visitor |
| Deepgram STT | browser speech recognition (prototype). Next step: stream mic audio up and run Deepgram server-side |
| Gemma LLM | Claude via the Anthropic SDK (`brain.py`) |
| Cartesia TTS | `voice.py` interface. espeak is the offline reference. Cartesia plugs in through its word timestamps and `visemes.from_words` |
| Simli / Anam face | our engine, `avatar_engine` (≈ $0 per minute on CPU instead of ≈ $0.0095) |
| hashed owner edit links, admin, usage minutes | same ideas, in `db.py` / `app.py` |
| Stripe Payment Link per bot | same: a checkout URL per bot. The webhook and billing portal are not in the prototype |

## What's not in the prototype yet

- Stripe webhook → plan changes, and the billing portal (plans are set in the DB for now).
- Server-side STT (Deepgram) for browsers without speech recognition and for better accuracy.
- A hosted TTS voice (Cartesia/ElevenLabs). espeak sounds robotic; the lips already sync to any TTS that gives timings.
- WebRTC/H.264 video instead of JPEG frames over WebSocket (about 0.7 MB/s per viewer today).
- Pending revisions or approval before edits go live, team accounts, and analytics.
- Horizontal scaling across machines. On one machine, rendering runs in one worker process per CPU core, at roughly one real-time conversation per core (measured: 3 at once on 4 cores, each at a full 25 fps).
