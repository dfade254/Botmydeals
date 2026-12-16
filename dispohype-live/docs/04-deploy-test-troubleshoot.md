# 4. Deploy on AWS (on only during shows), test, troubleshoot

The video server runs **only while a show is on**:

* **Always on (costs ~$0):** an AWS Lambda function with a public URL. It serves the player script, gives Bubble its tokens and, when a *host* asks for a token, switches the video server on. Viewer tokens never switch it on.
* **Only during shows:** an EC2 server running LiveKit + Caddy (HTTPS). It powers itself off when nobody has been live for 10 minutes (a host waiting on the host page keeps it on for at most 60 minutes). It is never on for less than 15 minutes after a start.
* A cold start takes about **1–2 minutes**. The host's player shows "starting" and connects by itself; tell hosts to open the host page a couple of minutes before showtime. Viewers who arrive early wait and connect automatically.

## Deploy on AWS (about 15 minutes, one script)

1. Log in to the AWS console and pick your region (top right, e.g. *US East (N. Virginia)*).
2. Open **CloudShell** (the `>_` icon in the top bar). It is a terminal that is already logged in to your account.
3. Get the code into CloudShell and run the script:
   ```bash
   git clone https://github.com/dfade254/Botmydeals.git
   cd Botmydeals/dispohype-live/deploy
   ./deploy-aws.sh create live.dispohype.com
   ```
   If the repository is private, upload a zip of the `dispohype-live` folder instead (CloudShell → Actions → Upload file), then `unzip` it and run the same script.
4. At the end it prints:
   * the **Elastic IP**. In your domain's DNS add an **A record** `live.dispohype.com` → that IP;
   * the **Lambda URL**, the **Bubble secret** and the **test passcode** (run `./deploy-aws.sh secrets` to see them again; they are stored in `~/.dispohype-live/` in CloudShell, so also put them in a password manager).
5. The server installs itself (about 3 minutes) and gets its HTTPS certificate once DNS points at it. If it powers off before your DNS is ready, that's fine: opening the host page switches it back on.

What the script creates (all named `dispohype-live`): an EC2 instance (default `c7i.xlarge`, 16 GB disk, set to *stop* on shutdown), an Elastic IP, a security group with only the video ports (no SSH port; use **EC2 → Connect → Session Manager** if you ever need a terminal), the Lambda function and its URL, and two IAM roles. The Lambda's role may only start and describe **this one instance**.

Other commands (in CloudShell, same folder):

| Command | What it does |
|---|---|
| `./deploy-aws.sh status` | Is the video server running or stopped? |
| `./deploy-aws.sh start` / `stop` | Manual switch (normally automatic) |
| `./deploy-aws.sh update` | After a `git pull`: uploads the new player script and token code to Lambda |
| `./deploy-aws.sh secrets` | Shows the values Bubble needs |

Bigger shows: change the instance type when it's stopped (EC2 → Instance state stopped → Actions → Instance settings → Change instance type), e.g. `c7i.4xlarge`.

### Other clouds or a VPS

The video server part (`docker-compose.yml`, `Caddyfile`, `livekit.yaml`, `idle-shutdown.py`, `server-setup.sh`) runs on any Ubuntu 24.04 machine with the ports in `deploy-aws.sh` open: copy those files plus a `.env` (DOMAIN, LIVEKIT_API_KEY, LIVEKIT_API_SECRET) to `/opt/dispohype` and run `sudo bash server-setup.sh`. The automatic power-on only exists for AWS: on a VPS with traffic included, the always-on cost is low anyway. To skip the idle shutdown, set `IDLE_MIN=100000` in `.env`. The token service then runs anywhere Node runs: `cd server && npm run dev` (see `server/server.js`).

## Two-device test (do this before touching Bubble)

1. **Phone A:** `https://<your Lambda URL>/host.html` → room `test-1`, enter the passcode → **Continue → Enable camera → Go live** → **Copy viewer link**.
2. **Phone B:** open the link → **Watch**.
   The first time the server is off: Phone A shows "starting" for 1–2 minutes, then the camera connects.
3. Pass when:
   * video and audio play within about 2 s, and a hand wave appears with well under 1 s delay;
   * the viewer count is 1 on both phones;
   * flip camera, mute and camera-off on A are reflected on B;
   * airplane mode on A for 5 s then off: both show "Reconnecting…" and resume without a reload;
   * ■ on A shows "Live ended" on B.

   Test iPhone Safari and Android Chrome, on Wi-Fi **and on cellular data**.

These test pages use the full built-in UI. In Bubble you use the bare player (doc 03). After testing, turn the test pages off: in CloudShell set `DEMO_PASSCODE=` (empty) in `~/.dispohype-live/secrets.env`, then run `./deploy-aws.sh update`.

## Operations

| Task | How |
|---|---|
| Is it on? | `./deploy-aws.sh status`, or EC2 console |
| Logs (server running) | EC2 → Connect → Session Manager, then `cd /opt/dispohype && sudo docker compose logs -f --tail=100 livekit` (or `caddy`); idle shutdown: `journalctl -u dispohype-idle` |
| Logs (token service) | CloudWatch → Log groups → `/aws/lambda/dispohype-live` |
| Change a secret | edit `~/.dispohype-live/secrets.env` in CloudShell, run `./deploy-aws.sh update` (and Bubble's API Connector for `BUBBLE_SHARED_SECRET`). LiveKit keys also live on the server in `/opt/dispohype/.env`: change both, then `sudo docker compose up -d` there |
| Idle timings | `/opt/dispohype/.env` on the server: `IDLE_MIN` (10), `LOBBY_MAX_MIN` (60), `BOOT_GRACE_MIN` (15) |

## Settings

| Name | Where | Secret | Purpose |
|---|---|---|---|
| `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | Lambda + server | **yes** | Generated by the script. Sign tokens. Never in a page |
| `BUBBLE_SHARED_SECRET` | Lambda + Bubble API Connector | **yes** | Only Bubble's server can request tokens |
| `DEMO_PASSCODE` | Lambda | yes | Enables the test pages. Empty = off (production) |
| `LIVEKIT_URL`, `INSTANCE_ID` | Lambda | no | Video server address and which instance to switch on |
| `DOMAIN` | server | no | HTTPS certificate |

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
* **Video server stack:** `docker compose up` with `Caddyfile` (HTTPS with a local certificate) and the `livekit/livekit-server:v1.14.0` image; `/rtc` routing and Bubble-style tokens through Caddy.
* **Switch-on / switch-off logic:**
  * Lambda handler with a fake EC2 API (`test/lambda.test.js`): host tokens start a stopped server, viewer tokens never do, and the "stopping" case waits before starting.
  * Lambda package build.
  * `idle-shutdown.py` against a real LiveKit: empty → off; host on the host page → stays on (up to 60 min); live → stays on; boot grace honoured.
  * The first-boot script unpacks correctly.
* **Player waits for a stopped server:** a viewer opened while LiveKit was off showed "starting", connected by itself when LiveKit came up, then received the host's video.
* **`bubble-lifecycle.e2e.cjs` with the exact Bubble snippets** (late token, re-render, `bubble_fn_dhl_*`, viewer count, cleanup) and **`two-device.e2e.cjs`** (host plus two viewers, camera flip, mic, end).
* **Unit tests** (`npm test`, also in GitHub CI): 13 tests.

Not tested (needs your AWS account, domain and phones):
* **`deploy-aws.sh` has not been run against a real AWS account.** Expect to read its output carefully the first time.
* A real EC2 cold start time, Let's Encrypt on your domain, the Lambda Function URL itself.
* Real iPhone and Android hardware, cellular networks and the TURN relay.
* Your Bubble app: API Connector, workflows, privacy rules.
* Load beyond three browsers. Load-test before large shows.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Host stuck on "starting" for more than 3 minutes | `./deploy-aws.sh status`. If it says stopped, check the Lambda logs for an EC2 permission error. If running: is the DNS A record pointing at the Elastic IP? Check `sudo docker compose logs caddy` on the server |
| Server switched itself off during a show | It only does that when nobody is publishing for 10 minutes. Check `journalctl -u dispohype-idle` and raise `IDLE_MIN` if needed |
| API Connector Initialize → 401 | Header must be `Bearer <secret>` (one space). Compare with `./deploy-aws.sh secrets` |
| Player stuck on connecting, console says `could not establish pc connection` | UDP 50000–60000 or TCP 7881 blocked: check the security group or cloud firewall. On the server, run `sudo docker compose logs livekit` and look for the external IP it found |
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
BASE=https://<lambda-url> LIVEKIT_WS=wss://live.dispohype.com BUBBLE_SHARED_SECRET=... node test/e2e/bubble-lifecycle.e2e.cjs
```
