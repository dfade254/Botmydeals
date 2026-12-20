"""Answers the visitor questions the script can't, with Claude (Opus 5.5 by default).

Streams events for the page:  {"type":"text","text":…}  {"type":"tool","name":…,"input":…}
and records what it cost. Tool calls only change the page (show a button or a slide);
their results are decided here."""
from __future__ import annotations

import re
from typing import AsyncIterator

from . import config, content, store

MAX_TOOL_ROUNDS = 3
_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
_TYPES = {"string": str, "integer": int}
REFUSAL = "Sorry, I can't help with that one. Is there anything else about the program I can answer?"


def validate(tool: dict, args) -> str | None:
    """Eager input streaming means the API doesn't validate tool inputs: we do."""
    schema = tool["input_schema"]
    if not isinstance(args, dict):
        return "input must be an object"
    if set(args) - set(schema["properties"]):
        return "unexpected fields"
    for name in schema["required"]:
        want = _TYPES[schema["properties"][name]["type"]]
        if name not in args or not isinstance(args[name], want) or isinstance(args[name], bool):
            return f"{name} must be a {schema['properties'][name]['type']}"
    return None


def run_tool(name: str, args: dict, b: dict) -> str:
    if name == "show_checkout_link":
        return "The checkout button is on screen."
    if name == "save_lead":
        return "Saved." if _EMAIL.match(str(args.get("email", "")).strip()) else "That email looks invalid; ask the visitor to repeat it."
    if name == "show_slide":
        n = args.get("number")
        return f"Number {n} is on screen." if isinstance(n, int) and 1 <= n <= len(b["steps"]) else f"There is no slide {n}."
    return "unknown tool"


def clean_messages(raw) -> list[dict]:
    """The page sends the recent conversation as plain text turns, ending with the visitor."""
    if not isinstance(raw, list) or not raw:
        raise ValueError("messages must be a non-empty list")
    out: list[dict] = []
    for m in raw[-12:]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            raise ValueError("bad message")
        text = str(m.get("content") or "").strip()[:700] or "…"
        if out and out[-1]["role"] == m["role"]:
            out[-1]["content"] += "\n" + text
        else:
            out.append({"role": m["role"], "content": text})
    while out and out[0]["role"] != "user":
        out.pop(0)
    if not out or out[-1]["role"] != "user":
        raise ValueError("the last message must be the visitor's")
    return out


def _price(model: str | None) -> dict:
    return config.PRICE["models"].get(model or config.MODEL, config.PRICE["other_model"])


def cost(usage, model: str | None = None) -> float:
    """What one call cost. With a fallback, usage.iterations lists every attempt (the declined one
    and the model that finished it); the top-level numbers cover only the last attempt."""
    g = lambda u, k: getattr(u, k, 0) or 0
    parts = [(it, getattr(it, "model", None) or model) for it in (getattr(usage, "iterations", None) or [])] or [(usage, model)]
    total = 0.0
    for u, m in parts:
        p = _price(m)
        total += (g(u, "input_tokens") * p["in"] + g(u, "output_tokens") * p["out"]
                  + g(u, "cache_read_input_tokens") * p["cache_read"] + g(u, "cache_creation_input_tokens") * p["cache_write"])
    return total


def tokens(usage) -> int:
    its = getattr(usage, "iterations", None) or [usage]
    return sum((getattr(u, "input_tokens", 0) or 0) + (getattr(u, "output_tokens", 0) or 0) for u in its)


def after_fallback(content: list) -> tuple[list, list]:
    """Split a reply at its last fallback block (where a declined model handed over).
    Returns (blocks to send back next turn, blocks the finishing model produced). Before the
    boundary only text is echoed; thinking and tool calls from the declined attempt are left out,
    and the fallback block stays exactly where it was."""
    cut = max((i for i, blk in enumerate(content) if getattr(blk, "type", "") == "fallback"), default=-1)
    if cut < 0:
        return list(content), list(content)
    echo = [blk for blk in content[:cut] if blk.type == "text"] + list(content[cut:])
    return echo, list(content[cut + 1:])


_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        # Credentials from the environment: ANTHROPIC_API_KEY, or a profile from `ant auth login`.
        _client = anthropic.AsyncAnthropic(max_retries=2, timeout=30.0)
    return _client


async def answer(slug: str, b: dict, type_: str, messages: list[dict]) -> AsyncIterator[dict]:
    if config.FAKE:
        async for ev in _fake(b, messages):
            yield ev
        return
    system = [{"type": "text", "text": content.system_prompt(b, type_), "cache_control": {"type": "ephemeral"}}]
    tools = content.tools(b, type_)
    by_name = {t["name"]: t for t in tools}
    msgs = list(messages)
    said = False
    for _ in range(MAX_TOOL_ROUNDS):
        final = None
        for attempt in range(3):
            try:
                async with client().beta.messages.stream(
                    model=config.MODEL,
                    max_tokens=2048,                     # room for some thinking plus a short answer
                    system=system, tools=tools, messages=msgs,
                    output_config={"effort": config.EFFORT},
                    # If Claude's safety checks decline an answer, the API finishes it on a
                    # fallback model in the same call instead of stopping.
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                ) as stream:
                    first = True
                    async for event in stream:
                        if event.type == "text" and event.text:
                            # Text after a tool call starts a new sentence: keep a space between them.
                            text = " " + event.text if first and said and not event.text[:1].isspace() else event.text
                            first, said = False, True
                            yield {"type": "text", "text": text}
                    final = await stream.get_final_message()
                break
            except ValueError:
                # Tool input the SDK could not parse: re-ask, unless words were already spoken.
                if said or attempt == 2:
                    raise
        store.add_spend(slug, "claude", cost(final.usage, final.model), tokens(final.usage))
        if final.stop_reason == "refusal":
            yield {"type": "text", "text": ("" if not said else " ") + REFUSAL}
            return
        echo, finished = after_fallback(final.content)
        tool_uses = [blk for blk in finished if blk.type == "tool_use"]
        if not tool_uses or final.stop_reason == "max_tokens":
            return
        msgs.append({"role": "assistant", "content": echo})   # thinking blocks kept, unmodified
        results = []
        for blk in tool_uses:
            tool = by_name.get(blk.name)
            err = "unknown tool" if tool is None else validate(tool, blk.input)
            if err:
                results.append({"type": "tool_result", "tool_use_id": blk.id, "is_error": True, "content": err})
                continue
            out = run_tool(blk.name, blk.input, b)
            if not out.startswith(("That email", "There is no", "unknown")):
                yield {"type": "tool", "name": blk.name, "input": blk.input}
            results.append({"type": "tool_result", "tool_use_id": blk.id, "content": out})
        msgs.append({"role": "user", "content": results})


async def _fake(b: dict, messages: list[dict]) -> AsyncIterator[dict]:
    """Offline stand-in for tests and demos: no API call, no cost."""
    q = messages[-1]["content"].lower()
    if "buy" in q and b["checkout"]:
        yield {"type": "tool", "name": "show_checkout_link", "input": {}}
        text = "Of course. The checkout button is on your screen now."
    else:
        text = f"Good question. In short, {b['business']} keeps it simple. Ask me anything else."
    for w in re.findall(r"\S+\s*", text):
        yield {"type": "text", "text": w}
