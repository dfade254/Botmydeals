# Hosting the course on Netlify

The course page is static (built from `courses/*.json`); three Netlify Functions do the rest:

| Function | Path | What it does |
|---|---|---|
| `ask` | `POST /api/bots/:slug/ask` | the learner's question → Claude Opus 5.5, streamed. 20 questions a minute per visitor; stops for the month at `GLOBAL_MONTHLY_USD` |
| `lead` | `POST /api/bots/:slug/lead` · `GET …/leads.csv` | emails from "Email me the details" (Netlify Blobs); the CSV needs `Authorization: Bearer $LEADS_KEY` |
| `event` | `POST /api/bots/:slug/event` | daily counts: starts, lessons reached, questions, offer, clicks (Netlify Blobs, store `stats`) |

Voice is the browser's own (free); the mic uses the browser's speech recognition (free, Chrome/Edge/Safari).

## Set up (once)

1. Netlify → **Add new site → Import an existing project → GitHub** → this repo. Leave the build settings: `netlify.toml` sets them.
2. **Site configuration → Environment variables**:
   - `ANTHROPIC_API_KEY` (required for Claude answers; without it she answers from the script and FAQ only). Mark it secret.
   - `LEADS_KEY`: any long random string, to download emails.
   - optional: `GLOBAL_MONTHLY_USD` (default 200), `BOTBUILDER_EFFORT` (default low).
3. Deploy. The course is at `/` and `/b/hic-100/`. Every push to `main` redeploys.

Download emails: `curl -H "Authorization: Bearer $LEADS_KEY" https://YOUR-SITE.netlify.app/api/bots/hic-100/leads.csv -o leads.csv`

## Change the course

Edit `courses/build_hic100.py` (or replace `courses/hic-100.json`), push, and Netlify rebuilds.
Another course: add `courses/<slug>.json`; it's served at `/b/<slug>/`.

## Run locally

```bash
cd netlify && npm install && npx netlify-cli dev     # needs ANTHROPIC_API_KEY in your environment
```
