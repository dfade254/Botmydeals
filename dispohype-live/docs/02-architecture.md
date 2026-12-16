# 2. Architecture

```mermaid
flowchart LR
  subgraph Page["Bubble page (your design, your chat)"]
    P["HTML element: video player<br/>DispoHypeLive.init({ui:false})"]
    BR["HTML element: token bridge"]
    BTN["Your buttons → Toolbox 'Run javascript'<br/>(host: startPreview / startBroadcast / endBroadcast…)"]
    J2B["Toolbox 'JavaScript to Bubble'<br/>bubble_fn_dhl_* events"]
  end
  subgraph Bubble["Bubble server"]
    WF["Backend workflow get_live_token<br/>(Current User decides host/viewer)"]
    U[("User.live_token")]
  end
  subgraph Server["Your server: AWS EC2 or VPS (docker compose)"]
    C["Caddy :443 (HTTPS)"]
    A["app :8787<br/>/api/token · /sdk/dispohype-live.js"]
    L["LiveKit :7880<br/>UDP 50000-60000 · TCP 7881 · TURN 3478"]
  end

  P -- "page load: Schedule API workflow" --> WF
  WF -- "API Connector, Bearer secret" --> C --> A
  A -- "signed token (10 min to join)" --> WF --> U --> BR --> P
  P -- "wss /rtc (signalling)" --> C --> L
  P <-- "WebRTC media (UDP)" --> L
  BTN --> P
  P -- "events" --> J2B
```

## Trust boundaries

* **Identity and role are decided on Bubble's server.** In a backend workflow, `Current User` is set by Bubble and cannot be faked from the browser. The browser can only ask "a token for me for this event".
* **Only Bubble can request tokens.** `/api/token` requires `Authorization: Bearer <BUBBLE_SHARED_SECRET>`. The secret lives in the API Connector (private header) and in the server's `.env`, never in a page.
* **Short-lived tokens.** A token lets you *join* for 10 minutes. LiveKit refreshes it inside the open connection, so long shows continue.
* **Viewers can only watch.** Their tokens have `canPublish: false` and `canPublishData: false`. Nobody can rename themselves (`canUpdateOwnMetadata: false`). The "live ended" signal is only trusted from the host role.
* **Nothing private in HTML.** The page contains the event id and the user's own token, nothing else. Names come from the signed token, so a username like `"</script>` cannot inject code.
* **Only 443 (plus WebRTC media ports) is public.** LiveKit's API port 7880 and the app's 8787 are firewalled and reached only through Caddy (`/rtc` → LiveKit, everything else → app).

## Project structure

```
dispohype-live/
├── deploy/                     run on your server
│   ├── install.sh              Docker + firewall + secrets + start (Ubuntu)
│   ├── docker-compose.yml      caddy + app + livekit
│   ├── Caddyfile               HTTPS and routing
│   ├── livekit.yaml            media ports, TURN
│   └── .env.example            settings (install.sh fills the secrets)
├── bubble/                     paste into Bubble
│   ├── 1-page-header.html      loads the player script
│   ├── 2-video-player.html     viewer video (bare)
│   ├── 3-host-camera.html      host camera (bare, driven by your buttons)
│   └── 4-token-bridge.html     hands the token to the player
├── public/                     served by the app
│   ├── sdk/dispohype-live.js   the player
│   └── host.html, watch.html   two-device test pages (passcode)
├── server/
│   ├── server.js               Node HTTP server
│   ├── src/index.js            /api/token, /api/demo-token, validation
│   ├── src/livekit-token.js    token signer (no dependencies)
│   ├── Dockerfile
│   └── test/                   unit tests + browser end-to-end tests
└── docs/
```
