# DispoHype Live

Live video for DispoHype's Bubble app without the Agora plugin. It uses **LiveKit Cloud** (WebRTC, <0.5 s latency) for video and a small **Cloudflare Worker** you own for tokens. Later phases add chat, presence and server-authoritative auctions to the same Worker. Bubble stays the system of record.

**Status: Phase 1 (one host broadcasts, viewers watch on other devices). Built and tested end to end against a local LiveKit server.** Phases 2–5 come after you confirm Phase 1 on your own two devices.

| Doc | Contents |
|---|---|
| [01 Technology decision](docs/01-technology-decision.md) | Comparison of 12 options, cost at 10/100/1k/10k viewers, **content-policy warning** |
| [02 Architecture](docs/02-architecture.md) | Diagrams (now and target), trust boundaries, project structure |
| [03 Bubble setup](docs/03-bubble-setup.md) | Plugins, data types, privacy rules, API Connector, backend workflow, pages, events |
| [04 Deploy / test / troubleshoot](docs/04-deploy-test-troubleshoot.md) | Env vars, deploy commands, two-device test, iOS/autoplay/permissions, what was and wasn't tested |

## Quick start (about 20 minutes to a two-phone test)

```bash
# 1. LiveKit Cloud: create a project, then Settings → Keys (URL, key, secret)
# 2. Worker
cd dispohype-live/worker
npm install && npx wrangler login
#    edit wrangler.toml → LIVEKIT_URL
npx wrangler secret put LIVEKIT_API_KEY
npx wrangler secret put LIVEKIT_API_SECRET
npx wrangler secret put BUBBLE_SHARED_SECRET     # openssl rand -base64 32
npx wrangler secret put DEMO_PASSCODE            # testing only
npm run deploy
# 3. Phone A: https://<worker>/host.html  → Enable camera → Go live → Copy viewer link
#    Phone B: open the link → Watch
```

## SDK (`public/sdk/dispohype-live.js`)

One script. It renders the whole host or viewer UI (black / white / #00FF00, mobile-first) into any element.

```html
<script src="https://YOUR-WORKER/sdk/dispohype-live.js"></script>
<div id="stage" style="height:100vh"></div>
<script>
  DispoHypeLive.configure({ livekitUrl: 'wss://YOUR-PROJECT.livekit.cloud' });
  DispoHypeLive.init({ role: 'viewer', container: '#stage', room: 'evt-123' });
  DispoHypeLive.provideCredentials({ token: '…from your server…' });
  DispoHypeLive.on('viewer_count_changed', e => console.log(e.count));
</script>
```

| Method | Phase 1 behaviour |
|---|---|
| `configure({livekitUrl, debug})` | Global settings |
| `init({role, container, room, credentials?, tokenProvider?, confirmEnd?})` | Mount a stage. Safe to call again on a Bubble re-render (it reuses the live session) |
| `provideCredentials({token, url?})` | Hand over a server-issued token (the Bubble bridge does this) |
| `joinRoom()` / `leaveRoom()` | Connect / disconnect (viewers auto-join) |
| `startPreview()` | Host: camera + mic preview, not yet live |
| `startBroadcast()` / `endBroadcast()` | Host: go live (publishes) / end (viewers get "Live ended") |
| `toggleMic()` `toggleCamera()` `switchCamera()` | Host controls (front/rear on phones) |
| `enableAudio()` | Viewer: unlock sound after an autoplay block |
| `getState()` | `{role, room, status, live, viewerCount}` |
| `on(event, fn)` / `off()` | Listen |
| `destroy()` | Stop everything and release the camera |

Each event is delivered three ways: `.on()`, a `window` CustomEvent `dispohype:<name>`, and Bubble's Toolbox `bubble_fn_dhl_<name>`.

`room_connected`, `room_disconnected`, `broadcast_started`, `broadcast_ended`, `viewer_count_changed`, `connection_quality_changed`, `connection_error`, `credentials_needed`, `status_changed`, `preview_started`, `mic_changed`, `camera_changed`, `destroyed`.

The remaining methods you listed belong to later phases and will be added there, built and tested, not stubbed now: `sendMessage` (P2), `pinItem` (P3), `startAuction` / `placeBid` (P4), with events `message_received`, `item_pinned`, `bid_received`, `auction_ended`, `winner_selected`.

## Roadmap

| Phase | Scope | Server pieces |
|---|---|---|
| **1 ✅** | Broadcast + watch, camera/mic/flip, viewer count, quality, auto-reconnect, Bubble bridge | `/api/token` |
| 2 | Bubble-authenticated chat: badges, timestamps, history, rate limits, mute/block | `LiveRoom` Durable Object (WebSocket hub) |
| 3 | Featured item card, pinned announcements, reactions, DO-based viewer count (viewers become `hidden` in LiveKit and can scale to 10k) | same DO |
| 4 | Timed bidding: server clock, min increments, anti-snipe, winner → Bubble webhook | same DO (single-threaded, so no races) |
| 5 | Moderation + admin console, co-host, LiveKit webhooks → Bubble (authoritative live/ended), load testing | `/webhooks/livekit`, admin endpoints |

## Tests

```bash
cd worker && npm test                 # unit tests (no network)
node test/e2e/two-device.e2e.cjs      # needs local livekit-server + npm run dev (see doc 04)
node test/e2e/bubble-lifecycle.e2e.cjs
```
