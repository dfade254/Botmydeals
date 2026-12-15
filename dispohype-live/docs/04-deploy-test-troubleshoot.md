# 4. Deploy, test, troubleshoot

## Step 1: LiveKit Cloud project (5 min)

1. Sign up at https://cloud.livekit.io and create a project (the free Build plan is enough for testing).
2. **Settings → Keys → Create key.** Copy the **WebSocket URL** (`wss://…livekit.cloud`), the **API key** and the **API secret**. The secret is shown once.

## Step 2: Deploy the Worker (10 min)

Requirements: Node 20+, a free Cloudflare account.

```bash
cd dispohype-live/worker
npm install
npx wrangler login                     # opens a browser once
```

Edit `wrangler.toml`:
* `LIVEKIT_URL`: your LiveKit WebSocket URL
* `ALLOWED_ORIGINS`: your Bubble domains (only matters for the demo endpoint)

Set the secrets. Each command prompts for the value, so the secrets never enter a file or your shell history:

```bash
npx wrangler secret put LIVEKIT_API_KEY
npx wrangler secret put LIVEKIT_API_SECRET
npx wrangler secret put BUBBLE_SHARED_SECRET   # generate: openssl rand -base64 32
npx wrangler secret put DEMO_PASSCODE          # any phrase; testing only
npm run deploy
```

`npm run deploy` copies the pinned `livekit-client` into `public/vendor/` and publishes the Worker. Your SDK and player library are then served from your own domain, with no third-party CDN at runtime. The deploy prints the URL, for example `https://dispohype-live.youraccount.workers.dev`. Check it at `…/api/health` → `{"ok":true,"livekit":true}`.

Optional: Workers → your worker → Settings → Domains & Routes → add `live.dispohype.com`.

### Environment variables

| Name | Where | Secret | Purpose |
|---|---|---|---|
| `LIVEKIT_URL` | wrangler.toml `[vars]` | no | Returned with tokens |
| `ALLOWED_ORIGINS` | wrangler.toml `[vars]` | no | CORS for `/api/demo-token` |
| `LIVEKIT_API_KEY` | `wrangler secret` | yes | Signs tokens (issuer) |
| `LIVEKIT_API_SECRET` | `wrangler secret` | **yes** | Signs tokens |
| `BUBBLE_SHARED_SECRET` | `wrangler secret` + Bubble API Connector header | **yes** | Only Bubble's server may request tokens |
| `DEMO_PASSCODE` | `wrangler secret` | yes | Enables `/api/demo-token`. **Delete for production**: `npx wrangler secret delete DEMO_PASSCODE` |

For local development, put the same names in `worker/.dev.vars` (git-ignored) and run `npm run dev`.

## Step 3: Two-device test (Phase 1 acceptance), no Bubble needed

1. **Phone A** (host): open `https://YOUR-WORKER/host.html`, choose a room (e.g. `test-1`), enter the passcode, tap **Continue → Enable camera → Go live**.
2. Tap **Copy viewer link** and send it to **phone B**, or open `https://YOUR-WORKER/watch.html?room=test-1` there and enter the passcode.
3. Pass criteria:
   * Video and audio play on B within ~2 s. Wave your hand: delay should be well under a second.
   * The viewer count shows 1 on both devices.
   * Flip the camera, mute the mic, toggle the camera on A: B follows.
   * Put A in airplane mode for 5 s and turn it back on. Both show "Reconnecting…", then resume without reloading.
   * Tap ■ on A: B shows "Live ended".
   * Test on **iPhone Safari** and **Android Chrome**, Wi-Fi and cellular. Cellular-to-cellular is the real-world test, because carriers' NAT is where weak setups fail. LiveKit Cloud includes TURN, so this should pass.

After this passes, follow `03-bubble-setup.md`.

## Browser rules you need to know

| Topic | What happens | How it's handled |
|---|---|---|
| **HTTPS** | Camera/mic only work on `https://` (or localhost) | Bubble and Workers are HTTPS. HTML elements must have **"Display as iframe" unchecked** |
| **Camera permission** | Browsers ask only after a tap, and iOS remembers "Don't allow" | The host taps **Enable camera** first. A blocked permission shows a clear message. On iPhone: Settings → Safari → Camera/Microphone → Allow |
| **Autoplay** | Video can autoplay muted. Sound needs a tap | Video always autoplays muted and `playsinline`. If the browser blocks sound, a **"Tap for sound"** button appears. On the demo page, the "Watch" tap already unlocks sound |
| **iOS Safari** | No element fullscreen. Safari pauses the camera when the host switches apps | Fullscreen falls back to filling the viewport. When the host returns, the camera track restarts automatically. Hosts should keep the page in front, and the screen is kept awake with the Wake Lock API |
| **Network changes** | Wi-Fi ↔ cellular, tunnels, short outages | LiveKit's ICE restart handles short drops. If the connection is fully lost, the SDK rejoins with backoff (1 s → 15 s, 8 tries), gets a fresh token if needed, and the host re-publishes automatically. It reacts immediately when the `online` event fires |
| **Two tabs, same user** | Same identity twice | The older tab shows "Opened elsewhere" |

## What was tested here, and what was not

Tested in this repository (cloud container, headless Chromium with a fake camera, **local open-source LiveKit server 1.14.0**, Worker via `wrangler dev`):

* `npm test`: 8 unit tests: token signature/claims, role grants, shared-secret auth, demo passcode, input validation, CORS, sanitisers.
* `test/e2e/two-device.e2e.cjs`: host on a 390×844 phone viewport goes live. One phone viewer and one desktop viewer receive **1280×720 video**. Viewer counts are correct on both sides. Mic/camera-flip work. A simulated Bubble re-render keeps the stream. Ending shows "Live ended" to viewers.
* `test/e2e/bubble-lifecycle.e2e.cjs`: uses the **exact Bubble snippets** in `bubble/`. The viewer waits for a token (`credentials_needed`). The token arrives via the bridge from `/api/token` with the Bubble secret. Duplicate bridge renders are ignored. A host name with quotes renders safely. `bubble_fn_dhl_*` hooks fire. Removing the element auto-destroys the session.

**Not tested** (needs your accounts or real devices):
* LiveKit **Cloud** and `wrangler deploy` (need your credentials). The protocol is the same as the local server that was tested.
* Real iPhone/Android hardware, camera flip on a real device, cellular networks, TURN relay.
* Your Bubble app itself: API Connector initialisation, backend workflow, privacy rules.

To run the E2E tests yourself: start `livekit-server --dev --node-ip 127.0.0.1` ([releases](https://github.com/livekit/livekit/releases)), run `npm run dev` with a `.dev.vars` pointing to `ws://127.0.0.1:7880` (`devkey` / `secret`), then `node test/e2e/two-device.e2e.cjs` (needs `playwright`).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| API Connector "Initialize call" → 401 | Header value wrong | Value must be `Bearer <secret>` with one space. Re-run `wrangler secret put BUBBLE_SHARED_SECRET` if unsure |
| Initialize → 400 "room must be…" | Room has spaces or symbols | Use `evt-` + unique id |
| Initialize → 500 "server not configured" | A secret is missing | Set it with `wrangler secret put …` |
| Stage stays on "Connecting…" | No token reached the SDK | Check that the bridge element is visible and not an iframe, that `Current User's live_token` is filled (Data tab), and that the `live_token` privacy rule allows "Me" |
| `credentials_needed` loops | Backend workflow did not run | Logs → Server logs → `get_live_token`. Common causes: the "Only when" condition is false, or the event's status is Ended |
| Console: `could not establish pc connection` | UDP blocked (corporate Wi-Fi) or a bad LiveKit URL | LiveKit Cloud falls back to TURN/TLS automatically. Check that `livekitUrl` in the header is `wss://…` |
| Host sees "Camera blocked" | Permission denied earlier | Reset the site's permission (lock icon → Permissions), then reload |
| Viewer has video but no sound | Autoplay policy | Tap "Tap for sound". On iPhone, also check the silent switch |
| Viewer sees "Opened elsewhere" | Same Bubble user on two devices | Expected. Use two different users |
| Video black only inside Bubble | HTML element is "Display as iframe" | Uncheck it |
| Nothing renders, console says `DispoHypeLive is not defined` | Header script URL wrong | Open `https://YOUR-WORKER/sdk/dispohype-live.js` in a browser. It must load |

Debugging: in the console, run `DispoHypeLive.configure({debug:true})` before `init`, or add `?debug` to the demo pages. `DispoHypeLive.getState()` shows role, room, status and viewer count.
