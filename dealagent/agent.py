"""Turns what a budtender said into deal and event posts, with Claude (Opus 5.5 by default).

One request per thing they say. The panel sends the drafts it is showing, so "make it 25%" or
"yes, post it" works without the server keeping a conversation. Claude answers in a fixed JSON
shape (structured outputs); the server still checks every post before anything goes to Bubble."""
from __future__ import annotations

import datetime as dt
import json
import re

from . import config, posts, store

SYSTEM = """You are the posting assistant for dispensaries listed on DispoHype, a site where shoppers find dispensary deals and events. A staff member at one store talks to you, often hurriedly and by voice, so the transcript may have recognition slips (brand names especially). Turn what they say into posts, read them back briefly, and publish only when they confirm.

How to answer:
- action "draft": you made or changed drafts, or need something. "say" reads the drafts back in one or two short spoken sentences (title, offer, dates) and ends with a question such as "Want me to post it?". If a date is missing, give your best reading and say it in the read-back ("I've put it on this Saturday") rather than asking a separate question. Ask only when you truly can't tell what the offer is.
- action "publish": only when the staff member clearly confirms the drafts shown ("yes", "post it", "looks good") and there are drafts. Return the drafts unchanged (or with the small change they asked for in the same breath). "say" is a short confirmation.
- action "cancel": they want to scrap the drafts. Return no posts.
- Always return the full current list of posts, not just the changed one. Keep posts the staff member didn't mention as they are.
- If they talk about something that isn't a deal or event for their store, say briefly that you only post deals and events, keep the drafts as they are, and use action "draft".

Making posts:
- kind "deal" for a price offer or discount, "event" for anything that happens at a time (pop-ups, vendor days, parties, classes, giveaways of non-cannabis merch).
- One post per distinct offer or event. "20% off Stiiizy and BOGO edibles" is two deals.
- Title: what a shopper scans for, under 60 characters, no emoji, no all caps. Put the offer and brand in it ("20% off all Stiiizy pods").
- Dates: work out the real calendar dates from the store's "today". "This weekend" is the coming Saturday and Sunday; "Friday" is the next Friday (today if today is Friday); "all month" runs to the last day of this month. A recurring weekly deal ("every Monday") gets repeat_days and runs four weeks from its first day unless they give an end. With no date at all, a deal runs today only.
- Times only when said; 24-hour HH:MM. Leave "" otherwise.
- Never invent prices, brands, limits or times. Keep fine print they said (limits, "while supplies last", "in-store only", "21+ with valid ID").
- Category: the product type the deal is on, "storewide" for whole-store deals, "" for events with no product focus.

Compliance: shoppers see these posts, and cannabis advertising rules are strict. Write titles and descriptions in neutral, factual wording. Add a plain-language note to compliance_flags (and mention it in "say") when what they asked for includes:
- health or medical claims ("cures anxiety", "helps you sleep", "pain relief");
- anything that appeals to minors (cartoon characters, candy or toy themes, kid language);
- free cannabis or cannabis giveaways, including "free pre-roll with purchase" (many states restrict these; merch giveaways are fine);
- language that encourages overconsumption or impairment ("get wrecked", "smoke till you drop");
- on-site consumption at an event, or anything about driving.
Don't refuse: flag it, write the post in compliant wording where you can, and let them decide. Posts with flags go to DispoHype for review before they show."""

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


def context(sess: dict, now: dt.datetime, drafts: list[dict], last_say: str, said: str) -> str:
    return (f"Store: {sess['n']}\n"
            f"Today: {now:%A %Y-%m-%d}, {now:%H:%M} store time ({sess['z']})\n"
            f"Drafts on screen now: {json.dumps(drafts) if drafts else 'none'}\n"
            f"You last said: {last_say or '(nothing yet)'}\n\n"
            f"The staff member says:\n<said>\n{said}\n</said>")


async def reply(sess: dict, said: str, drafts: list[dict], last_say: str) -> dict:
    """{action, say, posts}. Posts are raw: the caller checks them with posts.clean."""
    now = dt.datetime.now(posts.tz(sess["z"]))
    if config.FAKE:
        return _fake(now.date(), said, drafts)
    resp = await client().beta.messages.create(
        model=config.MODEL,
        max_tokens=8000,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": context(sess, now, drafts, last_say, said)}],
        output_config={"effort": config.EFFORT,
                       "format": {"type": "json_schema", "schema": posts.REPLY_SCHEMA}},
        # If Claude's safety checks decline, the API finishes on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    store.add_spend(sess["s"], "claude", _cost(resp.usage, resp.model))
    if resp.stop_reason == "refusal":
        return {"action": "draft", "say": REFUSAL_SAY, "posts": drafts}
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
        return {"action": "publish", "say": "Done, it's posted.", "posts": drafts}
    if s.startswith(("cancel", "scrap", "never mind")):
        return {"action": "cancel", "say": "Okay, scrapped.", "posts": []}
    pct = re.search(r"(\d{1,2})\s*(%|percent)", s)
    title = (f"{pct.group(1)}% off " if pct else "") + (said.split(" on ")[-1].strip(" .") if " on " in said else "today's special")
    post = {"kind": "event" if "pop-up" in s or "event" in s else "deal", "title": title[:60], "description": "",
            "brand": "", "category": "", "discount": f"{pct.group(1)}% off" if pct else "",
            "start_date": today.isoformat(), "end_date": today.isoformat(), "repeat_days": [],
            "start_time": "", "end_time": "", "fine_print": "",
            "compliance_flags": ["Health claim: say what the product is, not what it treats."] if "anxiety" in s else []}
    return {"action": "draft", "say": f"I've got {post['title']}, today only. Want me to post it?", "posts": drafts + [post]}
