# Bot Builder server: the low-cost design

An AI host (webinar, course or sales page) that costs a few cents per visitor.
It spends money only on what a script can't do, and caps that spend every month.

| What the visitor gets | Where it comes from | Cost |
|---|---|---|
| Her face and lip-sync | The visitor's browser (WebGL) | $0 |
| Slides, lessons, check-ins, wrap-up, FAQ answers | The script, played from recordings made once | $0 per visit (about $0.44 once per 20-minute webinar) |
| Answers to new questions | Claude Opus 5.5 on this server | about $0.01 each |
| Voice for those answers | Cartesia, cached by text (a repeated answer is free) | about $0.01 each |
| Listening | Push-to-talk: the browser's free speech recognition (Chrome, Edge, Safari); elsewhere a short clip to Deepgram | $0, or about $0.001 per question |

Change the model with `BOTBUILDER_MODEL` (default `claude-opus-5-5`) and how long it thinks with
`BOTBUILDER_EFFORT` (`low` by default, for quick spoken answers; `medium` or `high` think longer).
If Claude's safety checks decline an answer, the API finishes it on a fallback model in the same call.

## Run it

```bash
pip install -r requirements.txt
bash scripts/download_models.sh           # face model, for owners' portraits
cd web_demo && python3 build_parts.py && cd ..
cp .env.example .env                      # fill in the keys; never commit .env
set -a; . ./.env; set +a
uvicorn botbuilder.app:app --port 8000
```

Open http://localhost:8000, pick a format and press Create. You land on your
**owner link** (`/b/<id>#owner=<token>`): bookmark it, it's the only way to edit.
Share the same address without the `#owner=…` part with visitors.

With no keys at all it still runs: the script, FAQ answers and captions work,
and new questions get the built-in keyword answers. `BOTBUILDER_FAKE=1` gives
offline stand-ins (espeak voice, canned answers) for demos and tests.

## As the owner

Open **Host tools** on your owner link:

1. **Edit** what the host knows: slides or lessons, FAQ, offer, checkout link (https only). It saves to the server as you go.
2. **Record the missing lines now**: records every scripted line once with your Cartesia voice. Edit a slide and press it again: only the changed lines are recorded, and recordings of removed lines are deleted.
3. **Host's face**: pick a host from the library, or upload a front-facing photo (with consent) and the page uses that face.
4. **Colour scheme**: Midnight, Daylight, Forest, Noir & gold, Blush, Studio or Ocean. Each repaints the whole page (background, panels, text, slides, heading font). The accent follows the scheme unless you pick your own.
5. Watch **analytics** (all visitors), **this month's spend** against your cap, and **download emails** as CSV.

### Adding hosts to the library

```bash
python tools/add_avatar.py photo.jpg --id ava --name Ava     # → web_demo/avatars/ava.json + index.json
python tools/add_avatar.py --remove ava
```

Use photos you have the right to use: one face, looking at the camera, evenly lit, mouth closed. Needs `models/` (`scripts/download_models.sh`). Every bot owner can then pick the host; commit the new files to ship them.

## Endpoints

| | |
|---|---|
| `GET /b/{id}` | the visitor page, with the bot, its face and its recordings built in |
| `POST /api/bots` | create (needs `CREATE_KEY` if set) → owner token, shown once; only its hash is stored |
| `PUT /api/bots/{id}` | owner: save content (checked and trimmed server-side) and the scripted lines |
| `POST /api/bots/{id}/record` · `/portrait` | owner: record lines · build the face from a photo |
| `GET /api/bots/{id}/stats` · `/spend` · `/leads.csv` | owner |
| `POST /api/bots/{id}/ask` | a question → Claude Opus 5.5, streamed (server-sent events) |
| `POST /api/bots/{id}/tts` | voice for one line: only this bot's scripted lines and Claude's answers from the last 15 minutes, so it can't be used to voice anything else |
| `POST /api/bots/{id}/stt` | a push-to-talk clip (≤ 1.5 MB) → text |
| `POST /api/bots/{id}/event` · `/lead` | analytics and emails from visitors |
| `GET /api/avatars` · `/avatars/{host}.json` | the host library (names and thumbnails) · one host's face |
| `GET /narration/{id}/{file}` | recordings, cached for a year (each name is a hash of its text) |
| `GET /healthz` | which providers are on, and this month's total spend |

## Protection against surprise bills

- **Monthly caps**: `BOT_MONTHLY_USD` (default $25) per bot and `GLOBAL_MONTHLY_USD` (default $200) for the server. At a cap, paid calls stop and the page carries on from the script, the FAQ and captions.
- **Rate limits per visitor IP**: 12 questions a minute and 150 a day; 40 voiced lines a minute; 12 clips a minute; 5 bot creations an hour.
- Claude's instructions are built on the server from the saved content. The page never sends a prompt, only the visitor's recent conversation (12 turns, 700 characters each at most).
- Tool calls are checked before use. They can only show the checkout button or a slide, or ask the page to save an email.

## Launch checklist

- [ ] Set `ANTHROPIC_API_KEY`, `CARTESIA_API_KEY`, `CARTESIA_VOICE_ID`; `DEEPGRAM_API_KEY` is optional.
- [ ] Set `CREATE_KEY`, so strangers can't create bots on your bill.
- [ ] Set `BOT_MONTHLY_USD` and `GLOBAL_MONTHLY_USD` to what you're willing to spend.
- [ ] Run **one** server process (`Dockerfile` does), with a persistent volume for `/data` (SQLite, recordings, faces). Put it behind HTTPS: the mic only works on https pages.
- [ ] Try Cartesia once with a couple of lines before recording everything. Its request format here is from its docs (API version `2026-03-01`, model `sonic-3`) and hasn't been run against the live service.
- [ ] Back up `/data/botbuilder.db`.
- [ ] Tests: `BOTBUILDER_FAKE=1 pytest tests/test_server.py`.

## Not yet built

- Accounts and logins (the owner link is the login), custom domains and teams.
- Checkout inside the page: the button opens your checkout link (Stripe Payment Link or similar).
- More than one server process: move the rate limits and the recent-answer list from memory to Redis first.
