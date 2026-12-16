# 1. Technology decision

**Decision:** self-host the open-source **LiveKit server** (Apache-2.0) on your own AWS account. The video server (EC2) runs **only during shows**. An always-on AWS Lambda function signs tokens for Bubble, serves the player script and switches the video server on when a host shows up. No hosted video service, no Bubble video plugin, no per-minute fees.

```
Bubble (users, events, your design, your chat)
   │  backend workflow → POST https://<lambda-url>/api/token  (secret header)
   ▼
AWS Lambda (always on, ~free)      tokens + dispohype-live.js; host token → start EC2
   │
   ▼
EC2 video server (on only during shows, powers itself off when idle)
   ├─ Caddy      HTTPS (auto Let's Encrypt)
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
| Low cost | The server only runs during shows; you pay for those hours plus bandwidth (below) |

Rejected alternatives: hosted APIs (LiveKit Cloud, Daily, 100ms, Agora, Amazon IVS) all apply their own content policies. Mux, Cloudflare Stream and IVS low-latency channels are HLS, so they are too slow for bidding. Peer-to-peer WebRTC without a media server breaks past about 5 viewers, because the host's phone would upload one copy per viewer.

## Monthly cost (AWS, server on only during shows)

Assumes **40 live hours a month**. Each viewer receives about **0.45 GB per hour** (around 1 Mbps; phones get a smaller copy automatically).

Fixed costs, even in a month with no shows:
* Elastic IP (fixed address): ≈ $3.65 (AWS charges for every public IPv4 address).
* 16 GB disk: ≈ $1.30.
* Lambda: $0 at this volume (free tier: 1 million requests a month).

Server hours: c7i.xlarge ≈ $0.18 an hour. 40 show hours plus warm-up and the 10-minute idle tail ≈ 48 hours ≈ **$9**. Always on, it would be ≈ $130.

Bandwidth (data out to viewers, ≈ $0.09/GB, first 100 GB a month free) is the cost that grows:

| Average concurrent viewers | Data out / month | Approx. total per month |
|---:|---:|---:|
| 0 (no shows) | 0 | ≈ $5 |
| 10 | 0.18 TB | ≈ $20 |
| 100 | 1.8 TB | ≈ $170 |
| 1,000 | 18 TB | ≈ $1,600 (bigger instance during shows) |
| 10,000 | 180 TB | ≈ $13k, needs a 10 Gbps+ setup (see scaling) |

So with few viewers, AWS is now cheap. With many viewers, AWS bandwidth dominates: a VPS or dedicated server that includes traffic (e.g. Hetzner, ≈ €25–100 a month with ~20 TB) is 10–20× cheaper per viewer, but runs all month. The video server part is plain Docker, so you can move it by changing the DNS record. Prices are list prices as I understand them: check [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) before you rely on them.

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
