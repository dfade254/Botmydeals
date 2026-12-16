# 1. Technology decision

**Decision:** self-host the open-source **LiveKit server** (Apache-2.0) on a Linux server you rent and control: AWS EC2 or any VPS. A small Node service on the same machine signs tokens for Bubble and serves the player script. No hosted video service, no Bubble video plugin, and no per-minute fees.

```
Bubble (users, events, your design, your chat)
   │  backend workflow → POST https://live.dispohype.com/api/token  (secret header)
   ▼
Your server (Docker Compose)
   ├─ Caddy      HTTPS (auto Let's Encrypt)
   ├─ app        tokens + dispohype-live.js
   └─ LiveKit    WebRTC media server (video, < 0.5 s delay) + built-in TURN relay
   ▲
   └── browsers: Bubble HTML element running dispohype-live.js
```

## Why self-hosted LiveKit

| Need | How it's met |
|---|---|
| No vendor that can switch you off for content | You run the software. Only your server host's terms apply (see the note below) |
| Real-time, for auctions | WebRTC, about 0.2–0.5 s glass-to-glass. HLS products are 2–7 s behind |
| Works in Bubble | Bubble shows a plain HTML element. One script plays the video and survives Bubble re-renders (tested) |
| Your own design | The player draws **only the video**. Your Bubble design and chat stay as they are and react to events |
| Phones | Safari iOS 15+ and Chrome Android. Muted autoplay, "tap for sound", front/rear camera, auto-reconnect |
| Low cost | Server plus bandwidth only (below) |

Rejected alternatives: hosted APIs (LiveKit Cloud, Daily, 100ms, Agora, Amazon IVS) all apply their own content policies. Mux, Cloudflare Stream and IVS low-latency channels are HLS, so they are too slow for bidding. Peer-to-peer WebRTC without a media server breaks past about 5 viewers, because the host's phone would upload one copy per viewer.

## Monthly cost

Bandwidth is the real cost. Each viewer receives about **0.45 GB per hour** (around 1 Mbps; phones get a smaller copy automatically). The example below assumes **40 live hours a month**.

| Average concurrent viewers | Data out / month | AWS EC2 (c7i.xlarge ≈ $125 + data out ≈ $0.09/GB) | VPS with bundled traffic (e.g. Hetzner dedicated-vCPU, ≈ €25–50 incl. ~20 TB) |
|---:|---:|---:|---:|
| 10 | 0.18 TB | ≈ $135 | ≈ €25–50 |
| 100 | 1.8 TB | ≈ $290 | ≈ €25–50 |
| 1,000 | 18 TB | ≈ $1,700 (16 vCPU server) | ≈ €50–100 |
| 10,000 | 180 TB | ≈ $10–12k, needs a 10 Gbps+ setup (see scaling) | custom (dedicated servers, ≈ €1/TB overage) |

AWS charges for every GB sent to viewers, so it is the most expensive place to serve video. A VPS or dedicated server that includes traffic is 10–20× cheaper for the same stream. Everything here is plain Docker, so you can move between them by changing the DNS record. Prices are list prices as I understand them: check the [AWS EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) and your VPS provider's current pricing before you choose.

## Scaling notes

* In open-source LiveKit, **one room runs on one server**. So the biggest single show is limited by that machine's CPU and network card.
  * Rough guide (load-test before a big event): 4 vCPU handles a few hundred viewers of one 720p stream, and 16 vCPU low thousands.
  * 10,000 viewers in one room needs about 10 Gbps of output.
* Ways past that, when you get there:
  * a larger network-optimised instance;
  * LiveKit Egress → HLS through a CDN for overflow viewers (2–5 s delay; bids still go through your server);
  * multiple LiveKit nodes with Redis, for many shows at the same time.
* Many simultaneous shows scale easily: add servers. Each room is independent.

## Content policy, honestly

Self-hosting removes the video *service's* content rules. Your **server host's** acceptable-use policy still applies, and so does the law. [AWS's AUP](https://aws.amazon.com/aup/) prohibits illegal content and activity, as do Hetzner, DigitalOcean and the others. If DispoHype involves cannabis or other regulated products, have a lawyer confirm that your use is legal in the places you operate and acceptable under your chosen host's terms. Hosts that serve legal-cannabis businesses exist, and Docker makes moving easy. You are much less exposed here than with a streaming service, because the host only sees a server, not your content. But no host is "anything goes".
