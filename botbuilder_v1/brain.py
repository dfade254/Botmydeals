"""The conversational brain: visitor text in, spoken reply out (as a stream),
with UI actions as tool calls.

ClaudeBrain   Claude via the official SDK (Messages API, streaming, tools).
OfflineBrain  a keyword responder over the bot's own content, so the product
              runs and demos with no API key.

Both expose:  async for text in brain.reply(user_text, run_tool): ...
run_tool(name, input) -> str is awaited for each tool call; its string goes
back to the model as the tool result.
"""
from __future__ import annotations

import asyncio
import os
import re
from typing import AsyncIterator, Awaitable, Callable

from . import prompts
from .db import Bot

RunTool = Callable[[str, dict], Awaitable[str]]

MODEL = os.environ.get("BOTBUILDER_MODEL", "claude-opus-5-5")
MAX_TOOL_ROUNDS = 4
_TYPES = {"string": str, "integer": int}


def validate_tool_input(tool: dict, args) -> str | None:
    """Returns an error message, or None if args match the tool's schema.

    With eager input streaming the API no longer validates tool inputs, so the
    SDK's tolerant parser can hand back a partial or mistyped object."""
    schema = tool["input_schema"]
    if not isinstance(args, dict):
        return "input must be an object"
    extra = set(args) - set(schema["properties"])
    if extra:
        return f"unexpected fields: {sorted(extra)}"
    for name, prop in schema["properties"].items():
        if name not in args:
            return f"missing field: {name}"
        want = _TYPES[prop["type"]]
        if not isinstance(args[name], want) or isinstance(args[name], bool):
            return f"{name} must be a {prop['type']}"
    return None


class ClaudeBrain:
    def __init__(self, bot: Bot, client=None):
        import anthropic

        self.bot = bot
        # Credentials come from the environment: ANTHROPIC_API_KEY, or a profile
        # from `ant auth login`.
        self.client = client or anthropic.AsyncAnthropic(max_retries=2, timeout=30.0)
        self.system = [{"type": "text", "cache_control": {"type": "ephemeral"},
                        "text": prompts.system_prompt(bot)
                        + f"\n\nYou already greeted the visitor with: \"{prompts.greeting(bot)}\""}]
        self.tools = prompts.tools(bot)
        self._tool_by_name = {t["name"]: t for t in self.tools}
        self.messages: list[dict] = []

    async def reply(self, user_text: str, run_tool: RunTool) -> AsyncIterator[str]:
        self.messages.append({"role": "user", "content": user_text})
        produced: list[str] = []
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                final = None
                for attempt in range(3):
                    try:
                        async with self.client.beta.messages.stream(
                            model=MODEL,
                            max_tokens=1024,
                            system=self.system,
                            tools=self.tools,
                            messages=self.messages,
                            # Spoken chat: low effort keeps time-to-first-word short.
                            output_config={"effort": "low"},
                            # If Claude declines for policy reasons, the API retries
                            # on Anthropic's recommended fallback model in-call.
                            betas=["server-side-fallback-2026-07-01"],
                            fallbacks="default",
                        ) as stream:
                            async for event in stream:
                                if event.type == "text":
                                    produced.append(event.text)
                                    yield event.text
                            final = await stream.get_final_message()
                        break
                    except ValueError:
                        # Tool-input JSON the SDK could not parse at all: re-issue
                        # the turn (only if nothing was said yet, so we don't repeat).
                        if produced or attempt == 2:
                            raise
                if final.stop_reason == "refusal":
                    msg = "Sorry, I can't help with that one. Is there anything else about the offer I can answer?"
                    yield msg
                    self.messages.append({"role": "assistant", "content": msg})
                    return
                # Keep the whole content (thinking blocks included) in history.
                self.messages.append({"role": "assistant", "content": final.content})
                tool_uses = [b for b in final.content if b.type == "tool_use"]
                if not tool_uses:
                    return
                if final.stop_reason == "max_tokens":
                    # A truncated tool input parses as a valid partial object.
                    self.messages.append({"role": "user", "content": [
                        {"type": "tool_result", "tool_use_id": b.id, "is_error": True,
                         "content": "input was truncated; not run"} for b in tool_uses]})
                    return
                results = []
                for b in tool_uses:
                    tool = self._tool_by_name.get(b.name)
                    err = "unknown tool" if tool is None else validate_tool_input(tool, b.input)
                    if err:
                        results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": True, "content": err})
                    else:
                        results.append({"type": "tool_result", "tool_use_id": b.id,
                                        "content": await run_tool(b.name, b.input)})
                self.messages.append({"role": "user", "content": results})
        except asyncio.CancelledError:
            self._close_interrupted("".join(produced))
            raise

    def _close_interrupted(self, said: str) -> None:
        """The visitor cut in. Leave the history valid for the next turn."""
        last = self.messages[-1] if self.messages else None
        if last and last["role"] == "assistant" and not isinstance(last["content"], str):
            pending = [b for b in last["content"] if getattr(b, "type", None) == "tool_use"]
            if pending:
                self.messages.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": b.id, "content": "interrupted"} for b in pending]})
        if self.messages and self.messages[-1]["role"] == "user":
            self.messages.append({"role": "assistant",
                                  "content": (said.strip() + " …" if said.strip() else "…")
                                  + " (the visitor interrupted here)"})


_WORD = re.compile(r"[a-z0-9']+")
_STOP = set("a an the is are was were be to of and or in on for with what how do does can i you me my your it this that".split())
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def _words(s: str) -> set[str]:
    return {w for w in _WORD.findall(s.lower()) if w not in _STOP}


def _first_sentences(text: str, n: int = 2) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


class OfflineBrain:
    """No-LLM fallback: answers from the bot's FAQ/slides/lessons by word
    overlap and drives the same tools. Good for demos and tests, not for sales."""

    def __init__(self, bot: Bot):
        self.bot = bot
        self.slide = -1
        self.lesson = -1

    async def reply(self, user_text: str, run_tool: RunTool) -> AsyncIterator[str]:
        for piece in await self._answer(user_text, run_tool):
            yield piece

    async def _answer(self, text: str, run_tool: RunTool) -> list[str]:
        t = text.lower()
        c, bot = self.bot.content, self.bot
        tool_names = {x["name"] for x in prompts.tools(bot)}
        if re.search(r"\b(are you|you're|is this)\b.*\b(real|human|person|ai|bot|robot)\b", t):
            return [f"I'm an AI assistant for {bot.business}, shown as an animated avatar. "]
        m = _EMAIL.search(text)
        if m and "save_lead" in tool_names:
            await run_tool("save_lead", {"email": m.group(0), "note": text[:200]})
            return ["Thanks, I've noted your email so the team can follow up. "]
        if re.search(r"\b(buy|purchase|checkout|check out|sign me up|sign up|enrol|enroll|pay)\b", t):
            if "show_checkout_link" in tool_names:
                await run_tool("show_checkout_link", {})
                return ["Great. I've put the checkout button on your screen. ", "Any questions before you go ahead? "]
            return ["There isn't a checkout page set up yet, but I can note your email for the team. "]
        steps = c.get("slides") if bot.type == "webinar" else c.get("lessons") if bot.type == "course" else None
        if steps and re.search(r"\b(yes|start|begin|next|continue|go on|ready|sure|got it|understood|makes sense)\b", t):
            if bot.type == "course":
                if self.lesson >= 0 and re.search(r"\b(got it|understood|makes sense|yes)\b", t):
                    await run_tool("mark_lesson_complete", {"lesson": self.lesson})
                self.lesson += 1
                i = self.lesson
                if i >= len(steps):
                    return ["That's every lesson. Well done! ", "Ask me anything you'd like to review. "]
                if "show_slide" in tool_names and i < len(c.get("slides", [])):
                    await run_tool("show_slide", {"index": i})
                s = steps[i]
                return [f"Lesson {i + 1}: {s.get('title', '')}. ", _first_sentences(s.get("body", ""), 3) + " ",
                        "Does that make sense? "]
            self.slide += 1
            i = self.slide
            if i >= len(steps):
                if "show_checkout_link" in tool_names:
                    await run_tool("show_checkout_link", {})
                return [f"That's the end of the presentation. {c.get('offer', '')} ", "Any questions? "]
            await run_tool("show_slide", {"index": i})
            s = steps[i]
            return [f"{s.get('title', '')}. ", _first_sentences(s.get("body", ""), 3) + " ", "Shall I continue? "]
        # Retrieval over everything the bot knows.
        q = _words(text)
        best, best_score = None, 0.0
        cands = [(qa.get("q", "") + " " + qa.get("a", ""), qa.get("a", "")) for qa in c.get("faq", [])]
        cands += [(s.get("title", "") + " " + s.get("body", ""), s.get("body", "")) for s in c.get("slides", []) + c.get("lessons", [])]
        cands += [(c.get("about", ""), c.get("about", "")), (c.get("offer", ""), c.get("offer", ""))]
        for key, answer in cands:
            k = _words(key)
            if not k or not answer:
                continue
            score = len(q & k) / (len(q) ** 0.5 + 1e-6)
            if score > best_score:
                best, best_score = answer, score
        if best and best_score >= 0.3:
            return [_first_sentences(best, 2) + " "]
        return ["I'm not sure about that one. ",
                "If you share your email, I can have the team get back to you. " if "save_lead" in tool_names else ""]


def make_brain(bot: Bot):
    """Claude when credentials are configured, else the offline responder."""
    if os.environ.get("BOTBUILDER_OFFLINE") != "1" and _have_credentials():
        return ClaudeBrain(bot)
    return OfflineBrain(bot)


def _have_credentials() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    cfg = os.path.join(os.path.expanduser("~"), ".config", "anthropic")
    return os.path.isdir(cfg) and any(os.scandir(cfg))
