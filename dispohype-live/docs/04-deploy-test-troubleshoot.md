# 4. Deploy on your own server, test, troubleshoot

## Option A: AWS EC2 (about 20 minutes)

1. **EC2 → Launch instance**
   * Ubuntu Server 24.04 LTS (x86_64), type **c7i.xlarge** (4 vCPU, 8 GB) to start.
   * 30 GB gp3 disk. Create or choose an SSH key pair.
2. **Security group** inbound rules:

   | Port | Protocol | Source | Purpose |
   |---|---|---|---|
   | 22 | TCP | your IP | SSH |
   | 80, 443 | TCP | 0.0.0.0/0 | HTTPS (+ certificate challenge) |
   | 7881 | TCP | 0.0.0.0/0 | WebRTC over TCP (fallback) |
   | 3478 | UDP | 0.0.0.0/0 | TURN relay |
   | 50000–60000 | UDP | 0.0.0.0/0 | WebRTC media |
   | 30000–40000 | UDP | 0.0.0.0/0 | TURN relay ports |

3. **Elastic IP** → allocate and associate it with the instance, so the IP never changes.
4. **DNS**: in your domain's DNS (Route 53 or wherever dispohype.com lives), add an **A record** `live.dispohype.com` → the Elastic IP. Wait until `ping live.dispohype.com` shows that IP.
5. SSH in and run:
   ```bash
   sudo apt-get update && sudo apt-get install -y git
   git clone https://github.com/dfade254/Botmydeals.git && cd Botmydeals/dispohype-live/deploy
   ./install.sh live.dispohype.com
   ```
   If the repository is private, clone with a GitHub token, or copy just the `dispohype-live` folder from your computer: `scp -r dispohype-live ubuntu@<ip>:~/`.
   `install.sh` installs Docker and the firewall, generates all secrets into `deploy/.env`, and starts Caddy, the app and LiveKit. The HTTPS certificate is issued automatically on first start.
6. Check `https://live.dispohype.com/api/health` → `{"ok":true,"livekit":true}`.
7. `sudo cat .env` shows `BUBBLE_SHARED_SECRET` (for Bubble) and `DEMO_PASSCODE` (for the test pages).

## Option B: any VPS (Hetzner, DigitalOcean, OVH, Vultr, Linode…)

Same as above. Create an Ubuntu 24.04 server (4 dedicated vCPU / 8 GB to start) with a public IPv4 address, add the DNS A record, then run steps 5–7. `install.sh` configures the server's firewall. If the provider also has a cloud firewall, open the same ports there.

## Two-device test (do this before touching Bubble)

1. **Phone A:** `https://live.dispohype.com/host.html` → room `test-1`, enter the passcode → **Continue → Enable camera → Go live** → **Copy viewer link**.
2. **Phone B:** open the link → **Watch**.
3. Pass when:
   * video and audio play within about 2 s, and a hand wave appears with well under 1 s delay;
   * the viewer count is 1 on both phones;
   * flip camera, mute and camera-off on A are reflected on B;
   * airplane mode on A for 5 s then off: both show "Reconnecting…" and resume without a reload;
   * ■ on A shows "Live ended" on B.

   Test iPhone Safari and Android Chrome, on Wi-Fi **and on cellular data**.

These test pages use the full built-in UI. In Bubble you use the bare player (doc 03). After testing, turn the test pages off: set `DEMO_PASSCODE=` (empty) in `.env`, then run `sudo docker compose up -d`.

## Operations

| Task | Command (in `dispohype-live/deploy`) |
|---|---|
| Status | `sudo docker compose ps` |
| Logs | `sudo docker compose logs -f --tail=100 livekit` (or `app`, `caddy`) |
| Update after `git pull` | `sudo docker compose up -d --build` |
| Restart | `sudo docker compose restart` |
| Change a secret | edit `.env`, then `sudo docker compose up -d` (and update Bubble's API Connector if it was `BUBBLE_SHARED_SECRET`) |

Updates restart the containers, so do them when nobody is live. Back up `.env` somewhere safe (a password manager).

## Settings (`deploy/.env`)

| Name | Secret | Purpose |
|---|---|---|
| `DOMAIN` | no | Your live domain. HTTPS certificate and URLs |
| `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | **yes** | Invented by install.sh. Sign tokens. Never leave the server |
| `BUBBLE_SHARED_SECRET` | **yes** | Only Bubble's server can request tokens |
| `DEMO_PASSCODE` | yes | Enables the test pages. Empty = off (production) |
| `ALLOWED_ORIGINS` | no | Optional CORS for the demo endpoint |

## Browser rules

| Topic | What to know |
|---|---|
| HTTPS | Camera and autoplay need HTTPS. Bubble and your server are HTTPS. HTML elements must **not** be "Display as iframe" |
| Camera permission | Asked on the host's first tap (startPreview). If denied, iPhone users re-enable it in Settings → Safari → Camera/Microphone |
| Autoplay | Video always starts muted. Sound needs one tap ("Tap for sound", or your own button via `audio_blocked_changed`) |
| iPhone Safari | Video plays inline. Full screen uses your Bubble layout. If the host switches apps, iOS pauses the camera; it restarts automatically when they come back. The screen is kept awake while live |
| Network drops | Short drops are repaired automatically. If the connection is fully lost, the player rejoins with backoff (1–15 s), asking Bubble for a new token if needed, and the host re-publishes automatically |

## What was tested, and what wasn't

Tested in this repository (cloud container, headless Chromium with a fake camera):
* **The real production stack:** `docker compose up` with this `docker-compose.yml`, `Caddyfile` (HTTPS with a local certificate), the app image and the `livekit/livekit-server:v1.14.0` image.
  * The only sandbox changes were LiveKit pinned to 127.0.0.1 (no public IP there) and a proxy certificate added for `npm ci`.
  * Health, the player script, `/rtc` routing and Bubble-style tokens all work through Caddy.
* **`bubble-lifecycle.e2e.cjs` over HTTPS with the exact Bubble snippets:**
  * Token arrives late through the bridge; the bare player shows only the video.
  * Host is started by "Run javascript"-style calls; viewer receives 1280×720.
  * Bubble re-render keeps the stream; events reach `bubble_fn_dhl_*`; viewer count is correct after the host leaves; removing the element cleans up.
* **`two-device.e2e.cjs` over HTTPS with the demo pages:** host plus two viewers, counts, camera flip, mic, end.
* **Unit tests** (`npm test`, also in GitHub CI): 8 tests covering token signature and grants, Bubble secret, input validation, demo passcode, CORS.

Not tested (needs your server, domain and phones):
* Let's Encrypt on your real domain, and AWS/VPS public-IP discovery.
* Real iPhone and Android hardware, cellular networks and the TURN relay.
* Your Bubble app: API Connector, workflows, privacy rules.
* Load beyond three browsers. Load-test before large shows.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `install.sh` done, but the HTTPS page doesn't load | DNS A record not pointing at the server yet, or port 80/443 closed in the AWS security group. Run `sudo docker compose logs caddy` |
| API Connector Initialize → 401 | Header must be `Bearer <secret>` (one space). Compare with `.env` |
| Player stuck on connecting, console says `could not establish pc connection` | UDP 50000–60000 or TCP 7881 blocked: check the security group or cloud firewall. Run `sudo docker compose logs livekit` and look for the external IP it found |
| Works on Wi-Fi, not on cellular | TURN ports 3478/udp and 30000–40000/udp must be open |
| `credentials_needed` keeps firing | Backend workflow didn't run (Bubble → Logs → Server logs), or `live_token` is hidden by the privacy rule from the user themselves |
| Black video only inside Bubble | The HTML element is "Display as iframe": uncheck it |
| No sound | Browser autoplay rule: tap "Tap for sound". On iPhone, also check the silent switch |
| Host sees "Opened elsewhere" | Same Bubble user live in two tabs or devices |

Debug in the browser console with `DispoHypeLive.configure({debug:true})`, then reload. `DispoHypeLive.getState()` shows the current state.

### Running the tests yourself
```bash
cd dispohype-live/server && npm install && npm test
# end-to-end against your server (needs Playwright installed):
BASE=https://live.dispohype.com BUBBLE_SHARED_SECRET=... node test/e2e/bubble-lifecycle.e2e.cjs
```
