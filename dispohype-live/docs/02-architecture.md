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
  A["AWS Lambda, always on<br/>/api/token · /sdk/dispohype-live.js"]
  subgraph Server["EC2 video server: on only during shows"]
    C["Caddy :443 (HTTPS)"]
    L["LiveKit :7880<br/>UDP 50000-60000 · TCP 7881 · TURN 3478"]
    I["idle-shutdown timer<br/>(power off after 10 min with nobody live)"]
  end

  P -- "page load: Schedule API workflow" --> WF
  WF -- "API Connector, Bearer secret" --> A
  A -. "host token: StartInstances" .-> Server
  A -- "signed token (10 min to join)" --> WF --> U --> BR --> P
  P -- "waits until the server answers, then wss /rtc" --> C --> L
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
* **Only 80/443 (plus WebRTC media ports) is public on the video server.** LiveKit's API port 7880 is reached only through Caddy. No SSH port: use Session Manager.
* **Only hosts switch the server on.** The Lambda's role may only start and describe that one instance. Viewer tokens never start it, so a viewer bot can't run up your bill. The server stops itself; Lambda cannot stop it.

## Project structure

```
dispohype-live/
├── deploy/
│   ├── deploy-aws.sh           run in AWS CloudShell: creates everything
│   ├── server-setup.sh         first boot of the video server (Docker, idle timer)
│   ├── idle-shutdown.py        powers the server off when nobody is live
│   ├── docker-compose.yml      caddy + livekit
│   ├── Caddyfile               HTTPS
│   └── livekit.yaml            media ports, TURN
├── bubble/                     paste into Bubble
│   ├── 1-page-header.html      loads the player script, names the video server
│   ├── 2-video-player.html     viewer video (bare)
│   ├── 3-host-camera.html      host camera (bare, driven by your buttons)
│   └── 4-token-bridge.html     hands the token to the player
├── public/                     served by Lambda
│   ├── sdk/dispohype-live.js   the player
│   └── host.html, watch.html   two-device test pages (passcode)
├── server/
│   ├── lambda.mjs              Lambda entry: files, API, start EC2
│   ├── server.js               the same API as a plain Node server (local / VPS)
│   ├── src/index.js            /api/token, /api/demo-token, /api/status, validation
│   ├── src/livekit-token.js    token signer (no dependencies)
│   ├── scripts/build-lambda.mjs
│   └── test/                   unit tests + browser end-to-end tests
└── docs/
```
