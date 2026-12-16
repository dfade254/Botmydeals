# 3. Bubble setup: plug the video player into your existing design

Your layout, chat, buttons and colors stay as they are. You add **HTML elements** where the video goes, and **one backend workflow** that gets a token. Do the server setup in `04` first and confirm `https://YOUR-DOMAIN/api/health` works.

From `./deploy-aws.sh secrets` (in AWS CloudShell) you need: the **Lambda URL**, your video domain (e.g. `live.dispohype.com`) and the **Bubble secret**.

## Step 1: Plugins

* **API Connector** (by Bubble): required.
* **Toolbox** (by mintflow): required for host buttons ("Run javascript") and to receive player events ("JavaScript to Bubble").
* Remove the **Agora** plugin once this works, so two players don't fight over the camera.

## Step 2: Data

**User**: add `live_token` (text).
**LiveEvent** (use your existing live-event type if you have one): it needs a `host` (User) and a `status` (option set: Scheduled / Live / Ended). Optional: `started_at`, `ended_at`, `peak_viewers` (number).

**Privacy → User**: add a rule `This User is Current User` that can see all fields. Under **Everyone else**, make sure `live_token` is **unchecked**.

## Step 3: API Connector

Add API **`DispoHype Live`**
* Authentication: **Private key in header**. Key name `Authorization`, key value `Bearer YOUR_BUBBLE_SHARED_SECRET`
* Shared header: `Content-Type` = `application/json`

Add call **`Create token`**: Use as **Action**, **POST** `https://YOUR-LAMBDA-URL/api/token`, body type JSON:
```json
{ "room": "<room>", "user_id": "<user_id>", "name": <name>, "avatar_url": <avatar_url>, "role": "<role>" }
```
`<name>` and `<avatar_url>` have no quotes on purpose (they are filled with `:formatted as JSON-safe`). Uncheck "Private" on all five parameters.

Initialize with: room `evt-test`, user_id `test`, name `"Test"` (with the quotes), avatar_url `""`, role `viewer`. The response contains `url`, `token`, `room`, `identity`, `role`, `expires_at`.

## Step 4: Backend workflow `get_live_token`

Settings → API → enable **Workflow API and backend workflows**. Create API workflow `get_live_token` (**not** exposed as a public API), parameter `event` (LiveEvent).

1. **DispoHype Live – Create token**
   * room = `evt-` + `event's unique id`
   * user_id = `Current User's unique id`
   * name = `Current User's <your display name field>:formatted as JSON-safe`
   * avatar_url = `Current User's <your profile picture field>:formatted as JSON-safe`
   * role = `event's host is Current User` **:formatted as text** → yes: `host`, no: `viewer`
   * Only when: `Current User is logged in` and `event's status is not Ended`
2. **Make changes to Current User**: `live_token` = `Result of step 1's token`

Running this in a *backend* workflow is what makes it secure. The browser cannot pretend to be someone else or claim the host role.

## Step 5: Page header (once)

Settings → SEO / metatags → **Script/meta tags in header**: paste `bubble/1-page-header.html`. Replace the script address with your Lambda URL and `live.dispohype.com` with your video domain (the script prints both lines ready to copy).

The video server is off between shows. A host token switches it on; the player shows `server_starting` (also a `dhl_server_starting` event, and status `server_starting`) and connects by itself in 1–2 minutes, then fires `server_ready`. Show your own "Getting ready…" text on those events if you like.

## Step 6: Viewer page

In your existing design, put an **HTML element** where the video should be, at any size (a 9:16 box works well on phones).
* **Uncheck "Display as iframe"**. This matters: an iframe blocks autoplay and the camera.
* Paste `bubble/2-video-player.html`. Replace the bracketed text with *Insert dynamic data → Current page LiveEvent's unique id*.
* `fit: "cover"` fills the box and crops the edges. `"contain"` shows the whole picture with black bars.

Add a second, tiny **HTML element** (1×1 px, visible, not an iframe) with `bubble/4-token-bridge.html`. Replace the bracketed text with *Current User's live_token*.

Workflows:
* **Page is loaded** (only when Current User is logged in) → **Schedule API workflow** `get_live_token`, event = Current page LiveEvent, scheduled date = Current date/time.
* **A dhl_credentials_needed event** (see Step 8) → same schedule. The player asks for a fresh token after a long network outage.

The player shows only the video, plus a small "Tap for sound" button when the browser blocks audio (browsers require a tap for sound). Set `unmuteButton: false` in the snippet if you'd rather show your own button: listen for `audio_blocked_changed` and run `DispoHypeLive.enableAudio()` from it.

## Step 7: Host page

Same as the viewer page, but paste `bubble/3-host-camera.html` (plus the token bridge and the same two workflows). Then wire **your own buttons** with Toolbox **Run javascript**:

| Your button | Run javascript |
|---|---|
| Turn on camera (first; the browser asks permission) | `DispoHypeLive.startPreview();` |
| Go live | `DispoHypeLive.startBroadcast();` |
| End live | `DispoHypeLive.endBroadcast();` |
| Mic on/off | `DispoHypeLive.toggleMic();` |
| Camera on/off | `DispoHypeLive.toggleCamera();` |
| Flip camera | `DispoHypeLive.switchCamera();` |

Guard the host page itself: **Page is loaded**, only when `Current User is not Current page LiveEvent's host` → go to another page. Even if someone bypasses that, the token they get is a viewer token and they cannot broadcast.

## Step 8: Events into your design

Add Toolbox **JavaScript to Bubble** elements (1×1 px, **visible**, "Trigger event" checked). The player calls them automatically:

| bubble_fn suffix | Value | Use it to |
|---|---|---|
| `dhl_credentials_needed` | text | Re-schedule `get_live_token` (required) |
| `dhl_broadcast_started` | text | Show your LIVE badge. On the host page: set status = Live, started_at |
| `dhl_broadcast_ended` | text | Show your "Live ended" state. Host page: status = Ended, ended_at |
| `dhl_viewer_count_changed` | number | Show your viewer count. Host page: update peak_viewers if higher |
| `dhl_status_changed` | text | `connecting` / `connected` / `reconnecting` / `failed` / `idle`, for your own connection banner |
| `dhl_connection_quality_changed` | text | `excellent` / `good` / `poor` / `lost` (host's own upload) |
| `dhl_audio_blocked_changed` | text | `yes` / `no`, if you show your own "tap for sound" |
| `dhl_connection_error` | text | Error message, e.g. "Camera or microphone permission was blocked…" |

You can also read the state at any time with Run javascript: `DispoHypeLive.getState()`.

## How Bubble's quirks are handled (tested)

| Bubble behaviour | What the player does |
|---|---|
| Re-renders the HTML element | Moves the live video into the new element. No reconnect, and playback continues |
| Loads the header script twice | Second copy does nothing |
| Element script runs before the header script | Queued (`window.dhlQueue`) until ready |
| Token arrives seconds after the page | Waits, then connects |
| Same or expired token re-rendered | Ignored. Expired tokens cause `credentials_needed` |
| Page section removed (navigation) | Disconnects and releases the camera after 8 s |
| Same user opens a second tab | The older tab steps aside |
