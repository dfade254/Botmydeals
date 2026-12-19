# DispoHype deal agent

Dispensary staff tap a mic and say their deal or event. The agent writes the post, reads it back,
and posts it to the DispoHype Bubble site when they say "yes". Anything that might break cannabis
advertising rules gets flagged and goes to DispoHype for review instead of going live.

Brands get their own version for **featured products**: the same panel switches to it when Bubble opens a brand session (`"account_type": "brand"`), asks for product, type, details and where to buy it (picked from New Mexico's dispensaries), and posts to the `dealagent_create_product` workflow (`products.py`).

Shoppers get a third version for **finding deals**: they ask by voice ("flower in Albuquerque", "pre-rolls near me"), Claude turns it into filters (`finder.py`), and matching live deals from Bubble's Data API show as coupons. A shopper session is `"account_type": "shopper"`.

- **Try the demos (no server needed):** `demo/dispohype-voice-posting-demo.html` (stores), `demo/dispohype-brand-demo.html` (brands) and `demo/dispohype-deal-finder-demo.html` (shoppers, with made-up sample stores). Rebuild them with `python dealagent/demo/build.py` after changing `panel.html`.
- **Bubble setup (for Bubble's AI agent or a Bubble builder):** [BUBBLE_SETUP.md](BUBBLE_SETUP.md)
- **The panel:** `panel.html`, in DispoHype's black-and-neon-green look. To restyle it, change the variables at the top of its `<style>` block.

![The mic panel](preview.png)

## How it works

| Step | Where it runs | Cost |
|---|---|---|
| Bubble asks for a panel link for the signed-in store (`POST /api/session`, shared key) | Bubble server → agent | $0 |
| Listening | The phone records a clip and Deepgram transcribes it. Without a Deepgram key, the browser's own speech recognition is used; typing always works. | about $0.001 a deal |
| Drafting, editing ("make it 25%") and "yes, post it" (`POST /api/talk`) | Claude Opus 5.5, low effort, structured JSON output | about 1–2¢ a turn |
| Reading the reply aloud | The browser's own voice | $0 |
| Posting (`POST /api/publish`, or a spoken "yes") | Agent → Bubble backend workflow `dealagent_create_post` | $0 |

What protects the posts:
- The server checks every post before it reaches Bubble: dates are real and not over, end is after start, and text lengths are capped.
- Each post has a content key, so a double tap or a retry never creates a second copy.
- Panel links are signed, carry only one store, and expire after 12 hours.
- The panel can only be framed by the site's own domains.
- Each store has a monthly spending cap, and so does the whole service. When a cap is reached, the agent pauses.
- If Claude's safety checks decline a request, the API finishes it on a fallback model (`fallbacks: "default"`) in the same call.

## Run it

```bash
pip install -r dealagent/requirements.txt
cp dealagent/.env.example dealagent/.env      # fill it in; never commit .env
set -a; . dealagent/.env; set +a
uvicorn dealagent.app:app --port 8100
```

For credentials, run `ant auth login` or set `ANTHROPIC_API_KEY`. Try it offline with
`DEALAGENT_FAKE=1`, which gives canned drafts, posts nothing and bills nothing. Run the tests with
`pytest tests/test_dealagent.py`. Once it's hosted, `https://<your agent>/demo` is a try-it page with a working mic
(pretend posting, nothing is saved).

**Hosting:** use any host that gives a public https address and keeps a small disk, such as Render,
Railway or Fly.io. Build from the repository root with `docker build -f dealagent/Dockerfile -t dealagent .`,
mount a volume at `/data`, and set the variables from `.env.example`. Run one instance, because rate
limits are kept in memory. `GET /healthz` shows whether Bubble and listening are connected, and this
month's spend.
