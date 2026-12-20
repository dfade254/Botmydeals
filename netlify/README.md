# Hosting the course on Netlify

The course page is static (built from `courses/*.json`); three Netlify Functions do the rest:

| Function | Path | What it does |
|---|---|---|
| `ask` | `POST /api/bots/:slug/ask` | the learner's question → Claude Opus 5.5, streamed. 20 questions a minute per visitor; stops for the month at `GLOBAL_MONTHLY_USD` |
| `lead` | `POST /api/bots/:slug/lead` · `GET …/leads.csv` | emails from "Email me the details" (Netlify Blobs); the CSV needs `Authorization: Bearer $LEADS_KEY` |
| `event` | `POST /api/bots/:slug/event` | daily counts, and each session's progress (Netlify Blobs) |
| `turn` | `POST /api/bots/:slug/turn` | saves each question and the answer she gave |
| `sessions` | `GET /api/bots/:slug/sessions[/:sid]` | the session list and one conversation, for `/admin/` (needs the key) |
| `stripe` | `POST /api/stripe/webhook` | marks a session as paid when a Stripe checkout completes (needs `STRIPE_WEBHOOK_SECRET`) |
| `tts` | `POST /api/bots/:slug/tts` | the host's cloned voice (Cartesia): script lines and Claude's signed answers only, each cached so it's paid for once |
| `cleanup` | daily | deletes saved sessions older than 90 days (emails are kept) |

## The host's voice

Each course names its host's Cartesia voice in `courses/<id>.json` as `"cartesia_voice": "<voice id>"` (Daniel's
cloned voice for the Happy University courses). With `CARTESIA_API_KEY` set in Netlify, every line is spoken in that
voice: each script line is recorded the first time anyone hears it and then replayed free (Netlify Blobs, store
`voice`), and Claude's answers are voiced live. The function only voices the course's own lines, or an answer Claude
just gave on the site (signed by the `ask` function), so the voice can't be used to say anything else. Voice spending
counts toward `GLOBAL_MONTHLY_USD` together with Claude's. Without the key, or if Cartesia fails, the page uses the
visitor's browser voice. `CARTESIA_VOICE_ID`, if set, overrides the voice for every course.

## Taking payment with Stripe

1. In Stripe, create a **Payment Link** for the course (Product catalog → your product → Create payment link).
   Its address starts with `https://buy.stripe.com/`. Put it in the course's `checkout` field (in `courses/<id>.json`).
   Every "Enroll" button opens it. The page adds the visitor's session to the link, and their email if they gave it.
2. To see who paid: in Stripe, Developers → Webhooks → Add endpoint, URL `https://YOUR-SITE.netlify.app/api/stripe/webhook`,
   event `checkout.session.completed`. Copy its signing secret (`whsec_…`) into Netlify as `STRIPE_WEBHOOK_SECRET`,
   then redeploy. Paid sessions get a green "Paid" tag in `/admin/`. Your Stripe dashboard stays the record of payments.

## Reading the sessions

Open `https://YOUR-SITE.netlify.app/admin/` and enter your `LEADS_KEY` (at least 12 characters). You see every
session, newest first: when it started, how many lessons they reached, how many questions, and their email if they
left one. Click one to read the questions and answers, with the lesson that was on screen and whether the answer
came from the script/FAQ or from Claude. Visitors are told under the question box that conversations are saved
for 90 days.

Voice is the browser's own (free); the mic uses the browser's speech recognition (free, Chrome/Edge/Safari).

## Set up (once)

1. Netlify → **Add new site → Import an existing project → GitHub** → this repo. Leave the build settings: `netlify.toml` sets them.
2. **Site configuration → Environment variables**:
   - `ANTHROPIC_API_KEY` (required for Claude answers; without it she answers from the script and FAQ only). Mark it secret.
   - `LEADS_KEY`: a long random password (12+ characters). It opens `/admin/` (sessions) and the email download.
   - `CARTESIA_API_KEY` (optional, for the host's own voice): see "The host's voice". Mark it secret.
   - `STRIPE_WEBHOOK_SECRET` (optional): see "Taking payment with Stripe". Mark it secret.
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
