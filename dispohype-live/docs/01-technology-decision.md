# 1. Technology decision

**Recommendation:** use **LiveKit Cloud** for video and **one Cloudflare Worker** for everything you own: tokens now, and the chat, presence and auction "room brain" (a Durable Object per live room) in Phases 2–4. Bubble stays the system of record.

```
Bubble (users, events, items, admin)  ──server-to-server──►  Cloudflare Worker (tokens, later chat + auctions)
        │                                                            │ signs short-lived tokens
        └── HTML element + DispoHypeLive SDK ──── WebRTC ────► LiveKit Cloud (video, <0.5 s)
```

## Why this is the simplest reliable option for a Bubble app

1. **No Bubble streaming plugin.** Bubble plugins wrap a vendor SDK inside Bubble's element lifecycle, and that wrapper is where Agora integrations usually break: re-renders, duplicate initialisation, and token timing. Here, Bubble renders a plain `<div>`. One script owns the stream, and it is written to survive Bubble re-rendering it (this is tested; see `docs/04`).
2. **Sub-second latency is required for auctions.** HLS-based products (Mux, Cloudflare Stream, IVS low-latency channels, 100ms HLS) run 2–7+ seconds behind. With a 10-second countdown, viewers would bid on a picture that is several seconds old. WebRTC (LiveKit, IVS Real-Time, Daily, 100ms WebRTC) stays under about 0.5 s.
3. **One small backend you control.** Token signing needs a server secret, and Bubble cannot sign JWTs natively. A ~150-line Worker does it. The same Worker hosts the SDK file and, later, the authoritative auction and chat rooms. A Durable Object is single-threaded per room, so two bids can never race. That fixes the hardest auction problem with no locks, no queue and no database transactions.
4. **Exit path from vendor lock-in.** LiveKit's server is open source (Apache-2.0). If pricing or the content policy ever stops working for you, you can run the same server yourself and only change one URL. The SDK, the Worker and Bubble stay the same. No other hosted option here gives you that.
5. **Low fixed cost.** LiveKit has a free tier (Build) and a $50/month tier (Ship). Cloudflare Workers is free, or $5/month once you need Durable Objects.

## Comparison

Prices are public list prices, found on 2026-12-15 through web search. I could not open the vendors' pricing pages directly from this environment, so confirm every number on the linked page before you budget. "Viewer-hour" means one viewer watching for one hour.

| Option | What it is | Latency | Built-in chat | Bubble difficulty | List price per viewer-hour | Lock-in | Verdict |
|---|---|---|---|---|---|---|---|
| **LiveKit Cloud** | Managed WebRTC SFU (open source) | ~0.2–0.5 s | Data channels (we add a server for moderation) | Low with this SDK | ≈ $0.03 for minutes (60 × $0.0005 Ship overage) + bandwidth (≈ $0.12/GB per older docs, ≈ 0.45 GB/h) ≈ **$0.08** | **Low** (self-hostable) | ✅ **Chosen** |
| Amazon IVS Real-Time | Managed WebRTC "stages" | ~0.3 s | No (separate IVS Chat) | Medium (AWS IAM, stage + participant tokens via AWS SDK) | ≈ $0.072 per participant-hour (third-party figure, verify) | High (AWS-only) | Strong #2. Choose it if you are AWS-native |
| Amazon IVS Low-Latency | Managed RTMP → LL-HLS | 2–5 s | No | Medium | Input $/h + output per viewer-hour | High | Too slow for bidding |
| Daily.co | Managed WebRTC | ~0.3 s | Yes (app messages) | Low–medium | $0.004/participant-min ≈ **$0.24** | Medium | Easy, but ~3× the price at scale |
| 100ms | Managed WebRTC + HLS | WebRTC ~0.3 s / HLS 5 s+ | Yes | Medium | Streaming $0.0012/viewer-min (HLS) ≈ $0.072 | Medium | HLS is too slow. Aggregate reviews are weak (1.6/5 on Toolradar) |
| Mux Live | RTMP → (LL-)HLS | 4–7 s (LL) / 20 s+ | No | Medium (needs an OBS/RTMP encoder or a WHIP bridge) | ≈ $0.06 delivery + ≈ $1.5–1.9/h input | Medium | Great VOD/replays. Not for live bidding |
| Cloudflare Stream Live | RTMP/WHIP → HLS | several s | No | Medium | per-minute delivered (verify) | Medium | Same latency problem |
| Cloudflare Realtime SFU | Raw WebRTC SFU (no rooms) | ~0.3 s | No | **High** (you build rooms/signalling) | $0.05/GB after 1 TB/mo free ≈ **$0.02** | Medium | Cheapest bandwidth. A Phase 5+ cost lever at 10k+ viewers |
| Native WebRTC (P2P) | Browser to browser | ~0.2 s | DIY | High | "free" | None | Host uploads one copy per viewer. Fails past ~5 viewers on a phone |
| Supabase Realtime | Messaging / DB changes | ~50–150 ms | Yes | Medium | Plan-based | Medium | Fine for chat, but a second vendor. Durable Objects do the same job in the Worker we already need |
| Firebase | Realtime DB / Firestore | ~100 ms | Yes | Medium | Per read/write | High | Fan-out reads get expensive with live chat at 10k viewers |
| Agora (current) | Managed WebRTC | ~0.3 s | RTM | Plugin pain | Similar per-minute | High | The vendor is fine. The **Bubble plugin** is the problem |

### Estimated video cost per hour of live (list prices, no free tier, no volume discount)

Assumes about 1 Mbps average per viewer (simulcast plus adaptive quality on phones) ≈ 0.45 GB per viewer-hour.

| Concurrent viewers | LiveKit Cloud | IVS Real-Time | Daily | Cloudflare Realtime SFU (DIY) |
|---:|---:|---:|---:|---:|
| 10 | ~$0.84 | ~$0.72 | ~$2.40 | ~$0.23 |
| 100 | ~$8.40 | ~$7.20 | ~$24 | ~$2.25 |
| 1,000 | ~$84 | ~$72 | ~$240 | ~$22 |
| 10,000 | ~$840 (negotiate Enterprise) | ~$720 | ~$2,400 | ~$225 |

### Estimated monthly cost (40 live hours per month)

| Average concurrent viewers | LiveKit plan | LiveKit ≈ | Cloudflare | Total ≈ |
|---:|---|---:|---:|---:|
| 10 | Ship ($50, 150k min incl.) | $50 | $0–5 | **$50–55** |
| 100 | Ship + overage | $50 + ~$45 minutes + bandwidth beyond included ≈ $150–280 | $5 | **$150–290** |
| 1,000 | Scale ($500) + overage | ≈ $2,000–3,000 | $5–15 | **≈ $2–3k** |
| 10,000 | Enterprise (negotiated) | ≈ $15–30k list, typically much lower negotiated | $20–50 | talk to sales, or move viewers to Cloudflare Realtime SFU |

Under 100 viewers, the **free Build tier** (≈ 5,000 participant-minutes/month) covers development and the two-device tests. Bubble workload units for one token workflow per viewer join are small, but count them against your Bubble plan.

Sources: [LiveKit pricing](https://livekit.com/pricing), [LiveKit quotas](https://docs.livekit.io/deploy/admin/quotas-and-limits/), [LiveKit pricing blog](https://livekit.com/blog/towards-a-future-aligned-pricing-model), [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/), [IVS real-time costs](https://docs.aws.amazon.com/ivs/latest/RealTimeUserGuide/rt-costs.html), [Daily pricing](https://www.daily.co/pricing/video-sdk/), [Mux pricing](https://www.mux.com/docs/pricing/video), [Cloudflare Realtime pricing](https://developers.cloudflare.com/realtime/sfu/pricing/), [Durable Objects pricing](https://developers.cloudflare.com/durable-objects/platform/pricing), [100ms on Toolradar](https://toolradar.com/tools/100ms/pricing).

## ⚠️ Content and acceptable-use policy: read before launch

LiveKit's [Acceptable Use Policy](https://livekit.com/legal/acceptable-use-policy) lists **"drug paraphernalia"** and illegal activity involving **controlled substances** as prohibited content. Most video vendors have similar clauses, so check [AWS](https://aws.amazon.com/aup/), Daily and Cloudflare too.

If DispoHype shows or sells cannabis, THC/hemp products, vapes or accessories, even where that is legal in your state:

1. Before you go live with real products, get **written confirmation from the provider** that your use case is allowed. Have your lawyer review the live-sale and auction flows for your jurisdictions, including age verification and whether delivery or sale is allowed at all.
2. The architecture already gives you a fallback. **Self-hosted LiveKit** (same code, your own servers) takes the video vendor's AUP out of the picture. Your hosting provider's AUP still applies.
3. The demo uses **mock items only**. The auction module (Phase 4) records bids and winners. It does not take payments. Payment processors have their own restricted-business lists.
