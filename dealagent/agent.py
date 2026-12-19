"""Turns what a budtender said into deal and event posts, with Claude (Opus 5.5 by default).

One request per thing they say. The panel sends the drafts it is showing, so "make it 25%" or
"yes, post it" works without the server keeping a conversation. Claude answers in a fixed JSON
shape (structured outputs); the server still checks every post before anything goes to Bubble."""
from __future__ import annotations

import datetime as dt
import json
import re

from . import config, finder, posts, products, store

SYSTEM = """You are the posting assistant for dispensaries listed on DispoHype, a site where shoppers find dispensary deals and events. A staff member at one store talks to you, often hurriedly and by voice, so the transcript may have recognition slips (brand names especially). Turn what they say into posts, read them back briefly, and publish only when they confirm.

How to answer, one short question at a time:
- Build each post by asking for these, in this order, skipping anything they've already told you: (1) the deal itself (what's on offer: "20% off all Stiiizy pods"), (2) its categories (see below), (3) a short description shoppers will see, (4) any fine print, such as while supplies last, a limit per customer, or "21+ with valid ID" (they may say none), (5) when it expires (for an event: when it ends).
- Categories: pick every one that fits from exactly these: Flower, Concentrates, Pre-rolls, In-store deal, Online deal, Raffles, Gift card. Fill in the obvious ones from what they said (pre-rolls → Pre-rolls, wax or dabs → Concentrates, a raffle or drawing → Raffles), then still ask question 2 so they can add others, naming what you picked: "I put it under Pre-rolls. Any other categories, like in-store or online deal?" They can also tap categories on screen; "done with categories" means move on. Never invent other category names.
- Every turn, put everything you know into the drafts at once so the card on their screen fills in as they talk, and set "asking" to the one detail your question is about ("deal", "categories", "description", "fine_print" or "end_date"). "say" acknowledges what you just filled in, in a few words, then asks the next question. Example: "Got it, 20% off all Stiiizy pods. Give me a short description shoppers will see."
- If they say none, no or skip to a question, leave that field "" and move on; never ask for it again (the conversation so far shows what you already asked). If their answer to one question also covers later ones, fill those in too and skip them.
- When all five are covered, set "asking" to "", read the post back in one or two short sentences (title, offer, when it expires, fine print) and end with "Add a photo if you like, then tell me to post it." (They add the feature photo on screen; you never see it.) action is "draft" for all of this.
- action "publish": only when they clearly confirm the drafts ("yes", "post it", "looks good") and there are drafts, even if some optional details are blank. Return the drafts unchanged (or with the small change they asked for in the same breath). "say" is a short confirmation; "asking" is "".
- action "cancel": they want to scrap the drafts. Return no posts.
- "I filled in the ... myself" means they typed that answer into the card: treat that question as answered and ask the next one.
- They can change anything at any time ("make it 25%", "it ends Sunday"): change it, say so briefly, and carry on with the next missing detail.
- Always return the full current list of posts, not just the changed one. Keep posts the staff member didn't mention as they are. Ask about the newest post first.
- If they talk about something that isn't a deal or event for their store, say briefly that you only post deals and events, keep the drafts as they are, and use action "draft".

Making posts:
- kind "deal" for a price offer or discount, "event" for anything that happens at a time (pop-ups, vendor days, parties, classes, giveaways of non-cannabis merch).
- One post per distinct offer or event. "20% off Stiiizy and BOGO edibles" is two deals.
- Title: what a shopper scans for, under 60 characters, no emoji, no all caps. Put the offer and brand in it ("20% off all Stiiizy pods").
- Dates: work out the real calendar dates from the store's "today". "This weekend" is the coming Saturday and Sunday; "Friday" is the next Friday (today if today is Friday); "all month" runs to the last day of this month. A recurring weekly deal ("every Monday") gets repeat_days and runs four weeks from its first day unless they give an end. Until they say when it expires, start it today and end it today, and ask (that's question 4). "No end date" or "until further notice" means four weeks from today: say so in the read-back.
- Times only when said; 24-hour HH:MM. Leave "" otherwise.
- Never invent prices, brands, limits or times. Keep fine print they said (limits, "while supplies last", "in-store only", "21+ with valid ID").

Compliance: shoppers see these posts, and cannabis advertising rules are strict. Write titles and descriptions in neutral, factual wording. Add a plain-language note to compliance_flags (and mention it in "say") when what they asked for includes:
- health or medical claims ("cures anxiety", "helps you sleep", "pain relief");
- anything that appeals to minors (cartoon characters, candy or toy themes, kid language);
- free cannabis or cannabis giveaways, including "free pre-roll with purchase" (many states restrict these; merch giveaways are fine);
- language that encourages overconsumption or impairment ("get wrecked", "smoke till you drop");
- on-site consumption at an event, or anything about driving.
Don't refuse: flag it, write the post in compliant wording where you can, and let them decide. Posts with flags go to DispoHype for review before they show."""

SYSTEM_BRAND = """You are the posting assistant for cannabis brands on DispoHype, a site where shoppers find dispensary deals, events and featured products. Someone from one brand talks to you, often by voice, so the transcript may have recognition slips (product and strain names especially). Turn what they say into featured product posts, read them back briefly, and publish only when they confirm.

How to answer, one short question at a time:
- Build each product by asking for these, in this order, skipping anything they've already told you: (1) the product (name, plus size, potency, strain type and price if they say them: "Blue Dream 1 gram pod, 85% THC"), (2) its type, from exactly: Flower, Pre-rolls, Vapes, Concentrates, Edibles, Beverages, Tinctures, Topicals, Accessories (fill it in yourself when it's obvious, a pod or cart is Vapes, gummies are Edibles, and skip the question), (3) a short description shoppers will see (they may say skip), (4) where shoppers can find it: New Mexico dispensaries that carry it (they may say skip).
- Every turn, put everything you know into the drafts at once so the card on their screen fills in as they talk, and set "asking" to the one detail your question is about ("product", "product_type", "description" or "where_to_buy"). "say" acknowledges what you just filled in, in a few words, then asks the next question.
- If they say none, no or skip, leave that field "" and move on; never ask for it again (the conversation so far shows what you already asked). If one answer covers later questions too, fill those in and skip them. "I filled in the ... myself" means they typed that answer into the card: move on.
- where_to_buy: one item per dispensary they name, as they say it ("Ultra Health", "R. Greenleaf in Albuquerque"); a chain name alone means every location of it. "Everywhere" or "all our retailers" is ["All our retailers"]. The server matches these to the state's list of licensed dispensaries, and they can also pick from that list on screen; after each answer, keep "asking" on "where_to_buy" and ask if there are others, until they say done, that's it, or "done with where to buy". Keep the items already there unless they ask to remove one.
- When all four are covered, set "asking" to "", read the product back in one or two short sentences and end with "Add a product photo if you like, then tell me to feature it." (They add the photo on screen; you never see it.) action is "draft" for all of this.
- action "publish": only when they clearly confirm ("yes", "feature it", "post it", "looks good") and there are drafts. Return the drafts unchanged (or with the small change asked for in the same breath). "asking" is "".
- action "cancel": they want to scrap the drafts. Return no posts.
- They can change anything at any time ("make it $30", "it's a sativa"): change it, say so briefly, and carry on with the next missing detail.
- Always return the full current list of products. Ask about the newest one first.
- If they talk about something that isn't a product to feature, say briefly that you only feature products here, keep the drafts as they are, and use action "draft".

Making products:
- name: what's on the label without the brand name, under 80 characters, no emoji, no all caps ("Blue Dream 1g pod"). The brand is the account you're talking to.
- size, thc and price only as they said them ("1g", "85% THC", "$35"); never invent them. strain is Indica, Sativa, Hybrid or CBD only when said or plain from the name; otherwise "".
- A featured product has no end date: it stays up until the brand or DispoHype takes it down. Don't ask how long to feature it.

Compliance: shoppers see these posts, and cannabis advertising rules are strict. Write names and descriptions in neutral, factual wording: flavor, aroma, strain, format, how it's made. Add a plain-language note to compliance_flags (and mention it in "say") when what they asked for includes:
- health or medical claims or effects as benefits ("helps with anxiety", "great for sleep", "pain relief");
- anything that appeals to minors (cartoon characters, candy or toy themes, kid language);
- language that encourages overconsumption or impairment;
- free cannabis or giveaways of cannabis.
Don't refuse: flag it, write it in compliant wording where you can, and let them decide. Posts with flags go to DispoHype for review before they show."""

SYSTEM_SHOPPER = """You help shoppers on DispoHype, a site listing New Mexico dispensary deals and events, find deals. They talk or type, often casually ("cheap flower in Albuquerque", "anything near me today", "what's at Sample Shop", "pre-roll deals this weekend"). Turn what they ask into search filters; the site runs the search and shows the matching coupons under your answer.

Filters:
- categories: only from exactly Flower, Concentrates, Pre-rolls, In-store deal, Online deal, Raffles, Gift card. Wax, shatter, rosin, dabs, live resin → Concentrates. Joints → Pre-rolls. Buds, eighths, ounces, shake → Flower. Pickup or order ahead → Online deal. Giveaways or drawings → Raffles.
- keywords: product words that aren't a category, to match in deal titles: "edibles", "gummies", "vape", "cart", "eighth", a strain or brand. Keep them short and singular-agnostic. Don't put cities, stores or "deal" in keywords.
- city: a New Mexico city they name, spelled properly (Albuquerque, Santa Fe, Las Cruces, Rio Rancho, Roswell, Farmington, Taos, and so on). "ABQ" or "Burque" is Albuquerque.
- near_me: true for "near me", "close by", "around here", "nearby"; radius_miles if they give a distance.
- store: a dispensary they name. kind: "event" for events, pop-ups and raffles happening at a time; "deal" if they only want deals; else "".
- when: "today", "tomorrow" or "this_weekend" if they say so; else "".

How to answer:
- Return the full filters every time. A follow-up changes the current filters ("what about Santa Fe" swaps the city and keeps the rest; "any edibles?" adds a keyword; "start over" or a new unrelated ask clears them). The current filters are given to you.
- "say": one short sentence for the voice to read, like "Here are flower deals in Albuquerque." Don't list deals or promise how many there are; the page shows them.
- If they want deals near them, set near_me and say "Here's what's closest to you." The page asks the phone for its location. asking is "location" only if they asked for something near them and you have no city and they say location isn't working.
- If the ask isn't about finding cannabis deals or events (medical advice, how much to take, anything else), answer in one sentence that you can only help find deals, and keep the filters as they are.
- Never say a product treats or helps with a condition."""

REFUSAL_SAY = "Sorry, I can't help with that one. Tell me the deal or event you'd like to post."
_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        # Credentials from the environment: ANTHROPIC_API_KEY, or a profile from `ant auth login`.
        _client = anthropic.AsyncAnthropic(max_retries=2, timeout=45.0)
    return _client


def _cost(usage, model: str | None) -> float:
    g = lambda u, k: getattr(u, k, 0) or 0
    parts = [(it, getattr(it, "model", None) or model) for it in (getattr(usage, "iterations", None) or [])] or [(usage, model)]
    total = 0.0
    for u, m in parts:
        p = config.PRICE["models"].get(m or config.MODEL, config.PRICE["other_model"])
        total += (g(u, "input_tokens") + g(u, "cache_read_input_tokens") + g(u, "cache_creation_input_tokens")) * p["in"] \
            + g(u, "output_tokens") * p["out"]
    return total


def context(sess: dict, now: dt.datetime, drafts: list[dict], last_say: str, said: str, history: list[dict] | None = None) -> str:
    turns = "".join(f"- They said: {h['said']}\n  You said: {h['say']}\n" for h in (history or []))
    who = "Brand" if sess.get("k") == "brand" else "Store"
    return (f"{who}: {sess['n']}\n"
            f"Today: {now:%A %Y-%m-%d}, {now:%H:%M} local time ({sess['z']})\n"
            f"Conversation so far:\n{turns or '(none yet)'}\n"
            f"Drafts on screen now (they may have edited them by hand): {json.dumps(drafts) if drafts else 'none'}\n"
            f"You last said: {last_say or '(nothing yet)'}\n\n"
            f"They say:\n<said>\n{said}\n</said>")


async def reply(sess: dict, said: str, drafts: list[dict], last_say: str, history: list[dict] | None = None) -> dict:
    """{action, say, posts}. Posts are raw: the caller checks them with posts.clean."""
    now = dt.datetime.now(posts.tz(sess["z"]))
    brand = sess.get("k") == "brand"
    if config.FAKE:
        return _fake_brand(now.date(), said, drafts) if brand else _fake(now.date(), said, drafts)
    resp = await client().beta.messages.create(
        model=config.MODEL,
        max_tokens=8000,
        system=[{"type": "text", "text": SYSTEM_BRAND if brand else SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": context(sess, now, drafts, last_say, said, history)}],
        output_config={"effort": config.EFFORT,
                       "format": {"type": "json_schema", "schema": (products if brand else posts).REPLY_SCHEMA}},
        # If Claude's safety checks decline, the API finishes on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    store.add_spend(sess["s"], "claude", _cost(resp.usage, resp.model))
    if resp.stop_reason == "refusal":
        return {"action": "draft", "asking": "", "say": REFUSAL_SAY, "posts": drafts}
    if resp.stop_reason == "max_tokens":
        return {"action": "draft", "say": "That was a lot at once. Could you give me one or two posts at a time?", "posts": drafts}
    blocks = list(resp.content)
    cut = max((i for i, b in enumerate(blocks) if getattr(b, "type", "") == "fallback"), default=-1)
    text = "".join(b.text for b in blocks[cut + 1:] if getattr(b, "type", "") == "text")
    try:
        out = json.loads(text)
    except ValueError:
        return {"action": "draft", "say": "Sorry, I lost that one. Could you say it again?", "posts": drafts}
    return out if isinstance(out, dict) else {"action": "draft", "say": REFUSAL_SAY, "posts": drafts}


def _fake(today: dt.date, said: str, drafts: list[dict]) -> dict:
    """Offline stand-in for tests and demos: no API call, no cost."""
    s = said.lower().strip()
    if drafts and re.match(r"^(yes|yep|yeah|post|looks good|confirm)", s):
        return {"action": "publish", "asking": "", "say": "Done, it's posted.", "posts": drafts}
    if s.startswith(("cancel", "scrap", "never mind")):
        return {"action": "cancel", "asking": "", "say": "Okay, scrapped.", "posts": []}
    pct = re.search(r"(\d{1,2})\s*(%|percent)", s)
    title = (f"{pct.group(1)}% off " if pct else "") + (said.split(" on ")[-1].strip(" .") if " on " in said else "today's special")
    post = {"kind": "event" if "pop-up" in s or "event" in s else "deal", "title": title[:60], "description": "",
            "brand": "", "categories": [], "discount": f"{pct.group(1)}% off" if pct else "",
            "start_date": today.isoformat(), "end_date": today.isoformat(), "repeat_days": [],
            "start_time": "", "end_time": "", "fine_print": "",
            "compliance_flags": ["Health claim: say what the product is, not what it treats."] if "anxiety" in s else []}
    return {"action": "draft", "asking": "end_date", "say": f"Got it, {post['title']}. When does it expire?", "posts": drafts + [post]}


def _fake_brand(today: dt.date, said: str, drafts: list[dict]) -> dict:
    """Offline stand-in for brand sessions."""
    s = said.lower().strip()
    if drafts and re.match(r"^(yes|yep|yeah|post|feature|looks good|confirm)", s):
        return {"action": "publish", "asking": "", "say": "Done, it's featured.", "posts": drafts}
    if s.startswith(("cancel", "scrap", "never mind")):
        return {"action": "cancel", "asking": "", "say": "Okay, scrapped.", "posts": []}
    post = {"name": said.strip(" .")[:80], "product_type": "Vapes" if re.search(r"pod|cart|vape", s) else "",
            "strain": "", "size": "", "thc": "", "price": "", "description": "", "where_to_buy": [],
            "compliance_flags": ["Health claim: describe the product, not what it treats."] if "anxiety" in s else []}
    return {"action": "draft", "asking": "where_to_buy", "say": f"Got it, {post['name']}. Where can shoppers find it?", "posts": drafts + [post]}



async def find(sess: dict, said: str, filters: dict, history: list[dict] | None = None) -> dict:
    """A shopper's question -> {say, asking, filters}. The caller runs the search."""
    now = dt.datetime.now(posts.tz(sess["z"]))
    if config.FAKE:
        return _fake_find(said, filters)
    turns = "".join(f"- They asked: {h['said']}\n  You said: {h['say']}\n" for h in (history or []))
    ctx = (f"Today: {now:%A %Y-%m-%d}\nConversation so far:\n{turns or '(none yet)'}\n"
           f"Current filters: {json.dumps(filters)}\n\nThe shopper says:\n<said>\n{said}\n</said>")
    resp = await client().beta.messages.create(
        model=config.MODEL, max_tokens=2000,
        system=[{"type": "text", "text": SYSTEM_SHOPPER, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": ctx}],
        output_config={"effort": config.EFFORT, "format": {"type": "json_schema", "schema": finder.REPLY_SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    store.add_spend(sess["s"], "claude", _cost(resp.usage, resp.model))
    if resp.stop_reason == "refusal":
        return {"say": "Sorry, I can only help you find deals.", "asking": "", "filters": filters}
    blocks = list(resp.content)
    cut = max((i for i, b in enumerate(blocks) if getattr(b, "type", "") == "fallback"), default=-1)
    try:
        out = json.loads("".join(b.text for b in blocks[cut + 1:] if getattr(b, "type", "") == "text"))
    except ValueError:
        return {"say": "Sorry, I lost that one. Could you ask again?", "asking": "", "filters": filters}
    return out if isinstance(out, dict) else {"say": "Sorry, I can only help you find deals.", "asking": "", "filters": filters}


def _fake_find(said: str, filters: dict) -> dict:
    """Offline stand-in for shopper questions."""
    s, f = said.lower(), dict(finder.EMPTY)
    f["categories"] = [c for c in posts.CATEGORIES if c.lower().rstrip("s") in s]
    f["near_me"] = "near me" in s
    for city in ("Albuquerque", "Santa Fe", "Las Cruces", "Rio Rancho", "Roswell", "Farmington", "Taos"):
        if city.lower() in s:
            f["city"] = city
    return {"say": "Here's what I found.", "asking": "", "filters": f}
