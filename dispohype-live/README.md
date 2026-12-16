# DispoHype Live: self-hosted video player for Bubble

A live video player (viewer) and camera (host) that plugs into your **existing Bubble design**. It runs entirely on **your own server** (AWS EC2 or any VPS): open-source LiveKit for real-time video (< 0.5 s), plus a tiny Node service that gives Bubble-authenticated tokens. No hosted video service, no Bubble video plugin. Your chat and layout stay as they are.

| Doc | Contents |
|---|---|
| [01 Decision & cost](docs/01-technology-decision.md) | Why self-hosted LiveKit, AWS vs VPS bandwidth cost, scaling, content-policy note |
| [02 Architecture](docs/02-architecture.md) | Diagram, trust boundaries, file layout |
| [03 Bubble setup](docs/03-bubble-setup.md) | API Connector, backend workflow, where to paste each snippet, host buttons, events |
| [04 Deploy / test](docs/04-deploy-test-troubleshoot.md) | AWS EC2 or VPS step by step, two-phone test, operations, troubleshooting |

## Quick start

```bash
# On a fresh Ubuntu 24.04 server whose DNS name (e.g. live.dispohype.com) points to it:
cd dispohype-live/deploy
./install.sh live.dispohype.com          # Docker, firewall, secrets, HTTPS, start
# Phone A: https://live.dispohype.com/host.html   (passcode: sudo cat .env)
# Phone B: open the "Copy viewer link" link
```

## What goes into Bubble

| Snippet | Where |
|---|---|
| `bubble/1-page-header.html` | Settings → SEO → header (once) |
| `bubble/2-video-player.html` | HTML element where viewers see the video |
| `bubble/3-host-camera.html` | HTML element on the host page. Your buttons call `DispoHypeLive.startPreview()`, `startBroadcast()`, `endBroadcast()`, `toggleMic()`, `toggleCamera()`, `switchCamera()` |
| `bubble/4-token-bridge.html` | 1×1 HTML element on both pages |

Events for your design arrive in Toolbox "JavaScript to Bubble" elements named `dhl_<event>`: `broadcast_started`, `broadcast_ended`, `viewer_count_changed`, `status_changed`, `connection_quality_changed`, `audio_blocked_changed`, `connection_error`, `credentials_needed`, `room_connected`, `room_disconnected`. They are also available as `DispoHypeLive.on(name, fn)` and `window` events `dispohype:<name>`.

## Tests

```bash
cd server && npm install && npm test        # unit tests (also in CI)
node test/e2e/two-device.e2e.cjs            # BASE=https://your-domain (needs Playwright)
node test/e2e/bubble-lifecycle.e2e.cjs      # + BUBBLE_SHARED_SECRET=...
```
