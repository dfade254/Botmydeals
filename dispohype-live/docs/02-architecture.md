# 2. Architecture

## Phase 1 (built and tested in this repo)

```mermaid
flowchart LR
  subgraph Browser["Browser — Bubble page"]
    HE["HTML element<br/>DispoHypeLive.init()"]
    BR["Token bridge element<br/>provideCredentials(token)"]
    TB["Toolbox 'JavaScript to Bubble'<br/>bubble_fn_dhl_*"]
  end
  subgraph Bubble["Bubble (system of record)"]
    WF["Backend workflow<br/>get_live_token (Current User)"]
    DB[("User.live_token<br/>LiveEvent")]
  end
  subgraph CF["Cloudflare Worker (yours)"]
    TOK["POST /api/token<br/>Bearer BUBBLE_SHARED_SECRET"]
    SDK["/sdk/dispohype-live.js<br/>/vendor/livekit-client"]
  end
  LK["LiveKit Cloud<br/>WebRTC SFU"]

  HE -- "1 page load → Schedule API workflow" --> WF
  WF -- "2 API Connector (server-side, secret header)" --> TOK
  TOK -- "3 signed JWT (10 min to join)" --> WF
  WF -- "4 save" --> DB
  DB -- "5 Bubble live data re-renders" --> BR
  BR --> HE
  HE -- "6 WebRTC (host publishes / viewers subscribe)" --> LK
  HE -- "events" --> TB --> DB
  HE -. "loads" .-> SDK
```

**Trust boundaries**

* The browser never chooses its own identity or role. `Current User` inside a **backend** workflow is set by Bubble's server, and the backend workflow decides `host` vs `viewer` (`event's host is Current User`).
* The Worker accepts token requests only from Bubble's server, using a shared secret that lives in Bubble's API Connector (a private header) and in Cloudflare secrets. The secret never appears in HTML.
* The LiveKit API secret exists only in the Worker. Tokens are valid for 10 minutes to *join*. LiveKit refreshes them inside an open connection, so a 3-hour show does not drop.
* Viewer tokens have `canPublish: false`, so a viewer cannot broadcast even with a modified page. `canUpdateOwnMetadata: false` stops users from renaming themselves.
* Display names and avatars come from the signed token, not from text pasted into HTML. A username like `"</script>` cannot break the page.

## Target (Phases 2–5)

```mermaid
flowchart LR
  subgraph Client["Bubble page + DispoHypeLive SDK"]
    V["Video stage"]
    C["Chat / reactions / pinned item / bid panel"]
  end
  LK["LiveKit Cloud<br/>video only"]
  subgraph W["Cloudflare Worker"]
    T["/api/token"]
    RDO["LiveRoom Durable Object (one per live)<br/>• WebSocket hub (hibernating)<br/>• chat: sanitise, rate-limit, mute/block, history (SQLite)<br/>• presence → viewer count<br/>• pinned item / announcements<br/>• auction: single-threaded, server clock, anti-snipe"]
    WH["/webhooks/livekit<br/>(signature verified)"]
  end
  B["Bubble<br/>Data API + backend workflows"]

  V <-- WebRTC --> LK
  C <-- "WebSocket (room ticket signed by Worker)" --> RDO
  LK -- "room_started / room_finished / participant events" --> WH --> B
  RDO -- "auction_won, chat transcript, peak viewers (HMAC-signed)" --> B
  B -- "server-to-server: tokens, start auction, pin item" --> T
```

Why chat and auctions go on a Durable Object instead of LiveKit data messages:

* The **server** must validate every message and bid. With data messages, clients talk to each other and nothing in between can reject a bad bid. The DO is the single referee.
* One DO instance per room processes messages **one at a time**. Two bids arriving in the same millisecond are serialised, so the first valid one wins and the second is re-checked against the new price. No race conditions, by construction.
* It keeps **chat history**, counts viewers (so viewers can become `hidden` in LiveKit and scale to 10k), and keeps working even if video is down. Video and interaction stay independent, as you asked.

## Project structure

```
dispohype-live/
├── README.md                     quick start
├── docs/
│   ├── 01-technology-decision.md comparison, costs, policy notes
│   ├── 02-architecture.md        this file
│   ├── 03-bubble-setup.md        exact Bubble steps
│   └── 04-deploy-test-troubleshoot.md
├── bubble/                       paste-in snippets for Bubble
│   ├── 1-page-header.html
│   ├── 2-host-stage.html
│   ├── 2-viewer-stage.html
│   └── 3-token-bridge.html
├── public/                       served by the Worker
│   ├── sdk/dispohype-live.js     the SDK + UI (one file)
│   ├── host.html / watch.html    two-device test pages (demo passcode)
│   ├── index.html, demo.css
│   └── vendor/                   livekit-client, copied at build (npm run vendor)
└── worker/
    ├── src/index.js              routes, auth, validation
    ├── src/livekit-token.js      dependency-free LiveKit JWT signer
    ├── wrangler.toml             config (no secrets)
    ├── test/worker.test.js       unit tests (node --test)
    └── test/e2e/                 Playwright: two-device + Bubble-lifecycle tests
```
