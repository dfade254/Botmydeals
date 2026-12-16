# DispoHype Live: self-hosted video player for Bubble

A live video player (viewer) and camera (host) that plugs into your **existing Bubble design**. It runs in **your own AWS account**: open-source LiveKit for real-time video (< 0.5 s) on an EC2 server that is **on only during shows**, plus an always-on Lambda function that gives Bubble its tokens and switches the server on when a host arrives. About $5 a month with no shows, plus show hours and bandwidth. No hosted video service, no Bubble video plugin. Your chat and layout stay as they are.

**Start here: [GO-LIVE.md](GO-LIVE.md)**, the full checklist: AWS setup, phone test, and the step-by-step Bubble runbook.

| Doc | Contents |
|---|---|
| [01 Decision & cost](docs/01-technology-decision.md) | Why self-hosted LiveKit, monthly cost with the server on only during shows, scaling, content-policy note |
| [02 Architecture](docs/02-architecture.md) | Diagram, trust boundaries, file layout |
| [03 Bubble setup](docs/03-bubble-setup.md) | API Connector, backend workflow, where to paste each snippet, host buttons, events |
| [04 Deploy / test](docs/04-deploy-test-troubleshoot.md) | One-script AWS deploy, two-phone test, operations, troubleshooting |

## Quick start

```bash
# In AWS CloudShell (console → >_ icon):
git clone https://github.com/dfade254/Botmydeals.git && cd Botmydeals/dispohype-live/deploy
./deploy-aws.sh create live.dispohype.com   # prints: IP for your DNS A record, Lambda URL, secrets
# Phone A: https://<lambda-url>/host.html   (passcode printed; server starts in 1–2 min)
# Phone B: open the "Copy viewer link" link
```

## What goes into Bubble

| Snippet | Where |
|---|---|
| `bubble/1-page-header.html` | Settings → SEO → header (once) |
| `bubble/2-video-player.html` | HTML element where viewers see the video |
| `bubble/3-host-camera.html` | HTML element on the host page. Your buttons call `DispoHypeLive.startPreview()`, `startBroadcast()`, `endBroadcast()`, `toggleMic()`, `toggleCamera()`, `switchCamera()` |
| `bubble/4-token-bridge.html` | 1×1 HTML element on both pages |

Events for your design arrive in Toolbox "JavaScript to Bubble" elements named `dhl_<event>`: `broadcast_started`, `broadcast_ended`, `viewer_count_changed`, `status_changed`, `connection_quality_changed`, `audio_blocked_changed`, `connection_error`, `credentials_needed`, `room_connected`, `room_disconnected`, `server_starting`, `server_ready`. They are also available as `DispoHypeLive.on(name, fn)` and `window` events `dispohype:<name>`.

## Tests

```bash
cd server && npm install && npm test        # unit tests (also in CI)
node test/e2e/two-device.e2e.cjs            # BASE=https://your-domain (needs Playwright)
node test/e2e/bubble-lifecycle.e2e.cjs      # + BUBBLE_SHARED_SECRET=...
```
