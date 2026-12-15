# 3. Bubble.io setup (Phase 1)

Time: about 45 minutes. Before you start, finish **steps 1–3 of `04-deploy-test-troubleshoot.md`** (LiveKit project, Worker deployed, two-device test passing). Then you know the video path works before Bubble is involved.

You need these values:

| Value | Example | Secret? |
|---|---|---|
| Worker address | `https://dispohype-live.youraccount.workers.dev` | no |
| LiveKit URL | `wss://dispohype-abc123.livekit.cloud` | no |
| `BUBBLE_SHARED_SECRET` | 32+ random characters (see doc 04) | **yes**: only in the API Connector and Cloudflare |

---

## Step 1: Plugins

| Plugin | Why | Required? |
|---|---|---|
| **API Connector** (by Bubble) | Bubble's server calls the Worker for tokens | Yes |
| **Toolbox** (by mintflow) | "JavaScript to Bubble" elements, so SDK events can start Bubble workflows | Yes, for status/viewer-count updates. Video itself works without it |

You do **not** need the Agora plugin. Remove it once you have switched over, so two video SDKs don't fight over the camera.

## Step 2: Data

### Option set `LiveStatus`
Options: `Scheduled`, `Live`, `Ended`.

### Data type `User` (add fields)
| Field | Type | Notes |
|---|---|---|
| `live_token` | text | Short-lived video token written by the backend workflow |
| `can_host` | yes / no | Default **no**. Set to yes for approved business accounts |

### Data type `LiveEvent` (new)
| Field | Type | Notes |
|---|---|---|
| `title` | text | |
| `description` | text | |
| `host` | User | Who may broadcast |
| `status` | LiveStatus | Default `Scheduled` |
| `room_name` | text | Set to `evt-` + unique id right after creation |
| `scheduled_for` | date | |
| `started_at` | date | |
| `ended_at` | date | |
| `peak_viewers` | number | Default 0 |
| `cover_image` | image | For listings |

Types for later phases, so you can plan for them (don't create them yet): `FeaturedItem` (event, title, image, price_display, sort, pinned), `Auction` (event, item, starting_bid, min_increment, status, winning_amount, winner, ends_at), `Follow` (follower, host), `ModerationAction` (event, target, action, moderator, reason). In Phases 2–5, chat history and individual bids live in the room's Durable Object. Bubble receives the **results** (winner, transcript, peak viewers).

### Privacy rules (Data → Privacy)
* **User**: add a rule **"Me"**: `This User is Current User`, with all fields checked. In **Everyone else**, make sure **`live_token` is unchecked**. Nobody can read another user's token.
* **LiveEvent**: Everyone else can view all fields. "Allow auto-binding" stays **off**.

## Step 3: API Connector

Plugins → API Connector → **Add another API**

* **API Name:** `DispoHype Live`
* **Authentication:** `Private key in header`
  * Key name: `Authorization`
  * Key value: `Bearer YOUR_BUBBLE_SHARED_SECRET` (the word Bearer, a space, then the secret)
* **Shared header:** `Content-Type` = `application/json`

**Add a call**

| Setting | Value |
|---|---|
| Name | `Create token` |
| Use as | **Action** |
| Data type | JSON |
| Method / URL | `POST` `https://YOUR-WORKER/api/token` |
| Body type | JSON |

Body:
```json
{
  "room": "<room>",
  "user_id": "<user_id>",
  "name": <name>,
  "avatar_url": <avatar_url>,
  "role": "<role>"
}
```
`<name>` and `<avatar_url>` have **no quotes** on purpose. They will be filled with `:formatted as JSON-safe`, which adds the quotes and escapes any `"` in a username. If you put quotes here, a user named `Dana "The Plug"` would break the JSON.

Uncheck **Private** on all five parameters, so the backend workflow can set them. Test values for **Initialize call**: room `evt-test`, user_id `test-user`, name `"Test Host"` (with the quotes), avatar_url `""`, role `host`. You should get back `url`, `token`, `room`, `identity`, `role`, `expires_at`. If Initialize fails, see the troubleshooting table in doc 04.

## Step 4: Backend workflow

Settings → API → check **"This app exposes a Workflow API"**. Then open the Backend workflows editor.

**New API workflow** → name `get_live_token`
* "Expose as a public API workflow": **unchecked** (only your own pages schedule it)
* Parameter: `event`, type `LiveEvent`

**Action 1**: Plugins → `DispoHype Live - Create token`
| Param | Dynamic value |
|---|---|
| room | `event's room_name` |
| user_id | `Current User's unique id` |
| name | `Current User's username:formatted as JSON-safe` (use your display-name field) |
| avatar_url | `Current User's profile_picture:formatted as JSON-safe` |
| role | `event's host is Current User` → `:formatted as text` → "yes" text: `host`, "no" text: `viewer` |

Only when: `Current User is logged in and event's status is not Ended`

**Action 2**: Make changes to `Current User`
* `live_token` = `Result of step 1's token`

> Why a backend workflow? In a backend workflow that a page scheduled, **Current User is set by Bubble's server** and cannot be faked from the browser. If the token call ran in a page workflow, a determined user could alter the values sent from their browser and ask for a host token. Here, the browser can only ask "give *me* a token for *this* event". The answer (host or viewer) is decided on the server.

## Step 5: Page header (once, app-wide)

Settings → SEO / metatags → **Script/meta tags in header**: paste [`bubble/1-page-header.html`](../bubble/1-page-header.html) and replace `YOUR-WORKER` and `YOUR-PROJECT`.

## Step 6: Host page `live-host`

Page settings → Type of content: **LiveEvent**. Make the page (or a group) full-screen and black.

1. **HTML element** `Stage`: full width and height (for example a 100 % × 100 vh group, or fixed 390×760 inside a centered column). **Uncheck "Display as iframe"** (otherwise camera access and scripts are blocked). Paste [`bubble/2-host-stage.html`](../bubble/2-host-stage.html) and replace the bracketed text with *Insert dynamic data → Current page LiveEvent's unique id*.
2. **HTML element** `Token bridge`: 1×1 px, same group, visible. Uncheck "Display as iframe". Paste [`bubble/3-token-bridge.html`](../bubble/3-token-bridge.html) and insert *Current User's live_token*.
3. **Toolbox → "JavaScript to Bubble"** elements, each 1×1 px and **visible** (hidden elements are not rendered, so their functions don't exist):

| bubble_fn suffix | Trigger event | Value type | Value sent |
|---|---|---|---|
| `dhl_credentials_needed` | ✔ | text | room name |
| `dhl_broadcast_started` | ✔ | text | room name |
| `dhl_broadcast_ended` | ✔ | text | room name |
| `dhl_viewer_count_changed` | ✔ | number | viewers |

The SDK calls `bubble_fn_dhl_<name>(value)` automatically when such an element exists. Other events you can add the same way: `dhl_room_connected`, `dhl_room_disconnected`, `dhl_connection_quality_changed` (excellent/good/poor/lost), `dhl_connection_error` (message), `dhl_status_changed` (connecting/connected/reconnecting/failed/idle).

**Workflows on `live-host`:**

| When | Only when | Actions |
|---|---|---|
| Page is loaded | `Current User is not Current page LiveEvent's host` | Go to page `index` (protects the page itself) |
| Page is loaded | `Current User is Current page LiveEvent's host` | Schedule API workflow `get_live_token`: event = Current page LiveEvent, scheduled date = Current date/time |
| A `dhl_credentials_needed` event | — | Schedule API workflow `get_live_token` (same as above) |
| A `dhl_broadcast_started` event | `Current User is Current page LiveEvent's host` | Make changes to Current page LiveEvent: status = Live, started_at = Current date/time |
| A `dhl_broadcast_ended` event | same | Make changes to Current page LiveEvent: status = Ended, ended_at = Current date/time |
| A `dhl_viewer_count_changed` event | `dhl_viewer_count_changed's value > Current page LiveEvent's peak_viewers` | Make changes: peak_viewers = that value |

## Step 7: Viewer page `live`

Type of content **LiveEvent**. Same layout, with [`bubble/2-viewer-stage.html`](../bubble/2-viewer-stage.html) in the stage element and the same token bridge.

| When | Only when | Actions |
|---|---|---|
| Page is loaded | `Current User is logged in` | Schedule `get_live_token` (event = Current page LiveEvent) |
| Page is loaded | `Current User is logged out` | Show your sign-up popup. After login, schedule `get_live_token` |
| A `dhl_credentials_needed` event | logged in | Schedule `get_live_token` |
| A `dhl_broadcast_ended` event | — | (optional) show an "up next" group or the host's other events |

Viewers never create a LiveKit account. Their Bubble account is the identity.

## Step 8: Creating a live (host dashboard)

Button **"Create live"** (Only when `Current User's can_host is yes`):
1. Create a new LiveEvent: title = Input title's value, host = Current User, status = Scheduled
2. Make changes to Result of step 1: room_name = `evt-` + Result of step 1's unique id
3. Go to page `live-host`, data to send = Result of step 1

**Invite viewers**: the share link is `https://YOUR-APP/live/` + LiveEvent's unique id. Copy it with the Toolbox "Run javascript" action (`navigator.clipboard.writeText(...)`) or show it in a text field.

Add a privacy rule on LiveEvent so that only users with `can_host = yes` can create one (and only for themselves). Also add `Current User's can_host is yes` to the "Create live" workflow, so a token with `host` role can only exist for an approved host's own event.

## Step 9: Test

1. Device A (phone): log in as a `can_host` user, create a live, and open `live-host`. Tap **Enable camera**, then **Go live**.
2. Device B: log in as a different user and open the share link. Video should appear within about 2 seconds. The viewer count reads 1 on both devices.
3. In the Bubble Data tab, the LiveEvent status should now be `Live`, then `Ended` after you tap ■.

If something fails, open the browser console and run `DispoHypeLive.configure({debug:true})`, then reload. Every SDK event is logged. Also see the troubleshooting table in doc 04.

## How Bubble's quirks are handled

| Bubble behaviour | What the SDK does |
|---|---|
| HTML element re-renders (parent data changes) | `init()` with the same role and room **moves** the live session into the new element. No reconnect, and the video keeps playing (tested) |
| Script loaded twice (header + element, or page revisit) | Second copy exits immediately (`__dhl` guard) |
| Element scripts run before the header script finished | `window.dhlQueue.push(fn)` runs `fn` as soon as the SDK is ready |
| Token arrives seconds after the page renders | Session waits (`credentials_needed` event) and connects when the bridge provides it |
| Bridge re-renders with the same or an expired token | Ignored. Expired tokens trigger `credentials_needed` again |
| Single-page navigation removes the element | After 8 s detached, the session disconnects and releases the camera (tested) |
| Same user opens the live in a second tab | The older tab shows "Opened elsewhere" instead of fighting the new one |
