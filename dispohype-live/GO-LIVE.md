# DispoHype Live: go-live guide

Read this from top to bottom. **Part 1–3 are for you** (AWS, about 30 minutes plus DNS wait). **Part 4 is the runbook for whoever builds it in Bubble**: you, a developer, or an AI agent driving the Bubble editor. Give them Part 4 together with the three values from Part 2.

---

## Part 1: What you need before starting

| Item | Notes |
|---|---|
| An AWS account with billing set up | aws.amazon.com. Set a **billing alarm** (Billing → Budgets → e.g. $50/month) so you get an email if costs climb |
| Access to DNS for dispohype.com | Wherever the domain is managed (GoDaddy, Cloudflare, Route 53…). You'll add one A record |
| A video subdomain name | e.g. `live.dispohype.com`. It must be a subdomain not already in use |
| Bubble app on a **paid plan** | Backend workflows and header scripts need one |
| Bubble plugins | **API Connector** (by Bubble) and **Toolbox** (by mintflow). Both free |
| Two phones | One iPhone and one Android if possible, for the test |
| This code | The `dispohype-live` folder from the repository (branch `ccr-cad85cf3-9jdrwu`, or main once merged) |
| Legal check | If any product shown on stream is regulated (e.g. cannabis), confirm with a lawyer that it's legal where you operate and allowed under [AWS's Acceptable Use Policy](https://aws.amazon.com/aup/). Self-hosting removes the video vendor's rules, not the law or AWS's |

Expected cost: about **$5/month with no shows**; at 40 show hours/month, about **$20 with 10 viewers** and **$170 with 100 viewers**. Details: `docs/01-technology-decision.md`.

---

## Part 2: Deploy on AWS (you, about 15 minutes)

1. Log in to the AWS console. Top right, pick a region close to your viewers (e.g. **US East (N. Virginia)**). Keep using the same region.
2. Click the **`>_` CloudShell** icon in the top bar. A terminal opens; it is already logged in.
3. Get the code there:
   * Repository public, or you have a GitHub token: `git clone https://github.com/dfade254/Botmydeals.git && cd Botmydeals && git checkout ccr-cad85cf3-9jdrwu && cd dispohype-live/deploy`
   * Otherwise zip the `dispohype-live` folder on your computer. In CloudShell, **Actions → Upload file**, then `unzip dispohype-live.zip && cd dispohype-live/deploy`.
4. Run:
   ```bash
   ./deploy-aws.sh create live.dispohype.com
   ```
   It takes about 3–5 minutes. If it stops with an error, copy the last 20 lines and send them to me (or your developer). Don't re-run `create` after an error until someone has looked at it: parts may already exist.
   * If the error mentions **vCPU limit / VcpuLimitExceeded** (common on brand-new accounts): request a quota increase in **Service Quotas → EC2 → Running On-Demand Standard instances** to 8, or for now run `./deploy-aws.sh create live.dispohype.com c7i.large`.
5. At the end it prints a block **VALUES FOR BUBBLE** and **NEXT STEPS**. Save the whole output in a password manager. You can show it again any time with `./deploy-aws.sh secrets`.
6. **DNS:** in your domain's DNS add a record: Type **A**, Name **live**, Value **the IP it printed**, TTL 300 (on Cloudflare: **DNS only**, grey cloud, not proxied).
7. Wait 5–30 minutes for DNS. Check from your computer: `ping live.dispohype.com` shows that IP (no reply to the ping itself is fine).

The three values you hand to the Bubble builder:

| Value | Looks like | Secret? |
|---|---|---|
| **Lambda URL** | `https://abc123….lambda-url.us-east-1.on.aws` | no |
| **Video domain** | `live.dispohype.com` | no |
| **Bubble secret** | 40 random letters/digits | **yes**: it goes only into the API Connector's private header field |

---

## Part 3: Two-phone test (you, before anything in Bubble)

1. **Phone A:** open `<Lambda URL>/host.html`. Room `test-1`, enter the passcode from step 5 → **Continue → Enable camera**. The first time it shows "starting" for 1–2 minutes while the server boots. Then **Go live → Copy viewer link**.
2. **Phone B** (on cellular data, not Wi-Fi): open the link → **Watch**.
3. Passes when: video plays within a few seconds, delay is well under a second (wave your hand), the viewer count shows 1, and ■ on A shows "Live ended" on B.
4. Leave both closed for 15 minutes, then run `./deploy-aws.sh status` in CloudShell: it should say **stopped**. That's the money saver working.

If it fails, see the Troubleshooting table in `docs/04-deploy-test-troubleshoot.md`. Most common: DNS not pointing at the IP yet.

---

## Part 4: Bubble build runbook (for the person or agent doing it)

### Inputs (from the owner)
* `LAMBDA_URL`: e.g. `https://abc123.lambda-url.us-east-1.on.aws` (no trailing slash)
* `VIDEO_DOMAIN`: e.g. `live.dispohype.com`
* `BUBBLE_SECRET`: secret string
* The names of the existing live-event data type, its host field, its status field, the host and viewer pages, and the user's display-name and picture fields. **If you can't find them, ask the owner. Don't invent new ones.**

### Rules
* Work in the **Development** version. Deploy to Live only at step 4.12, after the tests pass.
* `BUBBLE_SECRET` goes **only** into the API Connector's private key field. Never into an HTML element, a page, "Run javascript", a text element or a database field. If it's exposed by mistake, stop and tell the owner (they rotate it with `deploy-aws.sh`).
* Don't change the existing design, chat or layout beyond what's listed. Don't delete the Agora plugin or elements until the owner confirms the new player works on Live (step 4.13).
* Every HTML element below: **uncheck "Display as iframe"**.
* Snippet files live in `dispohype-live/bubble/`. Paste them exactly, changing only the bracketed text and the URLs named.

### 4.1 Plugins
Install **API Connector** (by Bubble) and **Toolbox** (by mintflow), if not already installed.
✅ Check: both are listed under Plugins.

### 4.2 Data
1. Data → Data types → **User**: add field `live_token`, type **text**.
2. The live-event type (called **LiveEvent** here; use the existing one) must have `host` (User) and `status`. If status is missing, create an option set `LiveStatus` with Scheduled / Live / Ended and add `status` (LiveStatus). Optional fields: `started_at` (date), `ended_at` (date), `peak_viewers` (number).
3. Data → **Privacy → User**: there must be a rule **"This User is Current User"** that can see all fields, including `live_token`. In **Everyone else** (and any other rule), `live_token` must be **unchecked**.

✅ Check: viewing as another user, `live_token` is not visible.

### 4.3 API Connector
Plugins → API Connector → **Add another API**:
* API name: `DispoHype Live`
* Authentication: **Private key in header**. Key name: `Authorization`. Key value: `Bearer BUBBLE_SECRET` (the word Bearer, one space, the secret).
* Shared headers: `Content-Type` = `application/json`

Add a call:
* Name `Create token`. Use as **Action**. Data type **JSON**.
* **POST** `LAMBDA_URL/api/token`
* Body type JSON, body exactly:
  ```json
  { "room": "<room>", "user_id": "<user_id>", "name": <name>, "avatar_url": <avatar_url>, "role": "<role>" }
  ```
  (`<name>` and `<avatar_url>` have no quotes around them on purpose.)
* For all 5 parameters: uncheck **Private**. Initialize values: room `evt-test`, user_id `test`, name `"Test"` (with quotes), avatar_url `""` (two quote marks), role `viewer`.
* Click **Initialize call**.

✅ Check: the response shows `url`, `token`, `room`, `identity`, `role`, `expires_at`. Save. A 401 error means the header value is wrong (it must be `Bearer ` plus the secret).

### 4.4 Backend workflow `get_live_token`
1. Settings → API → check **Enable Workflow API and backend workflows**.
2. Backend workflows → New API workflow → name `get_live_token`. **Do not** check "Expose as a public API workflow". Add parameter `event`, type **LiveEvent**.
3. Step 1: Plugins → **DispoHype Live – Create token**:
   * `room` = `evt-` followed by dynamic `event's unique id`
   * `user_id` = `Current User's unique id`
   * `name` = `Current User's <display name field>:formatted as JSON-safe`
   * `avatar_url` = `Current User's <picture field>:formatted as JSON-safe` (if there's no picture field, type `""`)
   * `role` = `event's host is Current User:formatted as text`, with formatting for **yes** = `host` and **no** = `viewer`
   * Only when: `Current User is logged in and event's status is not Ended`
4. Step 2: **Make changes to a thing** → `Current User` → `live_token` = `Result of step 1's token`. Only when: `Result of step 1's token is not empty`.

### 4.5 Page header (app-wide, once)
Settings → SEO / metatags → **Script/meta tags in header**: paste `1-page-header.html` and change two things:
* `https://YOUR-LAMBDA-URL.lambda-url.us-east-1.on.aws` → `LAMBDA_URL`
* `wss://live.dispohype.com` → `wss://VIDEO_DOMAIN`

✅ Check: open `LAMBDA_URL/sdk/dispohype-live.js` in a browser and confirm it shows JavaScript code.

### 4.6 Event receivers (Toolbox "JavaScript to Bubble")
On **both** the host page and the viewer page, add these Toolbox **JavaScript to Bubble** elements. Settings for each: about 1×1 px, **visible**, **Trigger event** checked, **Publish value** checked, and the value type shown.

| Element's bubble_fn suffix | Value type | Required? |
|---|---|---|
| `dhl_credentials_needed` | text | **yes** |
| `dhl_broadcast_started` | text | yes |
| `dhl_broadcast_ended` | text | yes |
| `dhl_viewer_count_changed` | number | if the design shows a count |
| `dhl_status_changed` | text | optional (connection banner) |
| `dhl_server_starting` | text | optional ("Getting ready…" text) |
| `dhl_server_ready` | text | optional |
| `dhl_audio_blocked_changed` | text | only if you build your own "tap for sound" |
| `dhl_connection_error` | text | optional (show the message to the host) |

### 4.7 Viewer page
1. Place an **HTML element** where the video belongs in the existing design (a 9:16 box suits phones). Paste `2-video-player.html`. Replace `[Current page LiveEvent's unique id]` via **Insert dynamic data → Current page LiveEvent's unique id** (keep the `evt-` before it). If the page's type isn't LiveEvent, use whatever expression gives this event's unique id.
2. Add a second **HTML element**, 1×1 px, visible: paste `4-token-bridge.html`. Replace `[Current User's live_token]` with dynamic **Current User's live_token**.
3. Workflows:
   * **Page is loaded**, only when `Current User is logged in` → **Schedule API workflow** `get_live_token`, event = this page's LiveEvent, scheduled date = **Current date/time**.
   * **A JavaScript to Bubble event** from `dhl_credentials_needed` → the same Schedule API workflow.
   * `dhl_broadcast_started` → show the design's LIVE badge (e.g. set a custom state). `dhl_broadcast_ended` → show the design's "ended" state.
   * `dhl_viewer_count_changed` → set the count text to the element's value (number).
4. Logged-out visitors get no token, so the video stays blank. Show them the existing login prompt or a message.

### 4.8 Host page
1. Same as 4.7 steps 1–3, but paste `3-host-camera.html` instead of `2-video-player.html`.
2. Guard: **Page is loaded**, only when `Current User is not this LiveEvent's host` → go to the viewer page. (Even without the guard, non-hosts only get viewer tokens and can't broadcast.)
3. Wire the design's buttons with Toolbox **Run javascript** actions. Add new buttons where the design has none:

   | Button | Run javascript |
   |---|---|
   | Turn on camera (must be pressed first) | `DispoHypeLive.startPreview();` |
   | Go live | `DispoHypeLive.startBroadcast();` |
   | End live | `DispoHypeLive.endBroadcast();` |
   | Mic on/off | `DispoHypeLive.toggleMic();` |
   | Camera on/off | `DispoHypeLive.toggleCamera();` |
   | Flip camera | `DispoHypeLive.switchCamera();` |

4. Host-only workflows:
   * `dhl_broadcast_started` → Make changes to this LiveEvent: status = Live, started_at = Current date/time.
   * `dhl_broadcast_ended` → status = Ended, ended_at = Current date/time.
   * `dhl_viewer_count_changed` → if value > peak_viewers, set peak_viewers = value (optional).
   * `dhl_server_starting` → show text "Getting the studio ready… (1–2 min)". `dhl_server_ready` → hide it.

### 4.9 Remove Agora from these pages (keep it installed)
Hide or delete the Agora elements and workflows **on the host and viewer pages only**, so two players don't both grab the camera. Don't uninstall the plugin yet.

### 4.10 Test in Development (two devices)
Create a test LiveEvent (status Scheduled) whose host is test user A.
1. Device A, logged in as the host → host page (version-test URL). Press **Turn on camera** and allow access. The "Getting ready" text may show for 1–2 minutes. Then the camera preview appears. Press **Go live**.
2. Device B, logged in as a different user → viewer page for the same event. The video plays (muted until tapped), the LIVE badge shows, and the count is 1.
3. Press **End live** on A → B shows the ended state, and the event's status is Ended.

✅ All of these must pass:
* video within a few seconds, with under 1 s delay;
* the viewer count is correct;
* end works;
* Bubble → Logs → Server logs shows `get_live_token` running without errors;
* the browser console has no red errors from `dispohype`.

### 4.11 Security checks
* View the page source / HTML elements: the Bubble secret appears **nowhere**. Only the API Connector holds it.
* Logged in as a viewer, open the host page URL → redirected (and couldn't broadcast anyway).
* `live_token` is not visible to other users (Privacy, 4.2).

### 4.12 Deploy
Deploy the Development version to **Live**, then repeat test 4.10 on the live URL with both phones (one on cellular).

### 4.13 Hand back to the owner
Report: what was added (fields, API call, workflow, elements, pages), the test results, and anything you couldn't do. The owner then decides whether to uninstall Agora.

### If something goes wrong

| Symptom | Fix |
|---|---|
| Initialize call → 401 | Header must be exactly `Bearer <secret>` |
| Video area stays black, `dhl_credentials_needed` keeps firing | `get_live_token` isn't running (check Server logs), or Privacy hides `live_token` from the user themselves |
| Host stuck on "Getting ready" for more than 3 minutes | The owner runs `./deploy-aws.sh status` in CloudShell; check that the DNS A record points at the IP |
| Works in Chrome but black in Bubble | "Display as iframe" is still checked on an HTML element |
| No sound | Normal browser rule: tap the video ("Tap for sound") |
| Camera blocked on iPhone | Settings → Safari → Camera/Microphone → Allow, then reload |

---

## Part 5: Show day

* **Host:** open the host page **2–3 minutes before** showtime and press Turn on camera (this boots the server), then Go live when ready.
* Viewers can open the page early. They wait, and the video starts when the host goes live.
* The server switches itself off about 10 minutes after the show ends. Nothing to do.
* Bigger show coming (hundreds of viewers or more): while the server is stopped, change it to a larger instance (EC2 → Instances → Actions → Instance settings → Change instance type → e.g. `c7i.4xlarge`), and run a test show first.

## What's not tested yet
The AWS setup script hasn't been run on a real AWS account, and real phones, cellular data and your Bubble app haven't been tested. Parts 2–4 are where those get proven. Keep the Agora version until 4.12 passes.
