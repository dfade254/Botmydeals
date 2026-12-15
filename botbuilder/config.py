"""Settings, all from the environment. Secrets never go in code or in the repo."""
from __future__ import annotations

import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("BOTBUILDER_DATA", ROOT / "data" / "botbuilder"))
PAGE_TEMPLATE = ROOT / "web_demo" / "index.template.html"
DEFAULT_AVATAR = ROOT / "web_demo" / "avatar.json"

# Claude answers the questions the script can't. Haiku 5.5 is the low-cost choice.
MODEL = os.environ.get("BOTBUILDER_MODEL", "claude-haiku-5-5")

CARTESIA_API_KEY = os.environ.get("CARTESIA_API_KEY", "")
CARTESIA_VOICE_ID = os.environ.get("CARTESIA_VOICE_ID", "")
DEEPGRAM_API_KEY = os.environ.get("DEEPGRAM_API_KEY", "")

# Who may create bots. Set it for launch so only you (and people you give it to) can.
CREATE_KEY = os.environ.get("CREATE_KEY", "")
# Behind a proxy (Fly, Render, nginx) the visitor's IP is in X-Forwarded-For.
TRUST_PROXY = os.environ.get("TRUST_PROXY", "") == "1"

# Spending caps in US dollars per calendar month. When one is reached, the page
# keeps working from the script, the FAQ and captions; only the paid extras pause.
BOT_MONTHLY_USD = float(os.environ.get("BOT_MONTHLY_USD", "25"))
GLOBAL_MONTHLY_USD = float(os.environ.get("GLOBAL_MONTHLY_USD", "200"))

# Provider prices used for the caps (keep in step with your plans).
PRICE = {
    "in": 0.10 / 1e6, "out": 0.50 / 1e6,               # Claude Haiku 5.5, prompts under 100K tokens
    "cache_read": 0.01 / 1e6, "cache_write": 0.125 / 1e6,
    "tts_char": 49 / 1_250_000,                         # Cartesia Startup plan, ~1 credit per character
    "stt_sec": 0.0077 / 60,                             # Deepgram Nova-3 pay as you go
}

# Bot "fake" providers for tests and offline demos: espeak voice, canned answers.
FAKE = os.environ.get("BOTBUILDER_FAKE", "") == "1"


def have_claude() -> bool:
    if FAKE:
        return True
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    cfg = pathlib.Path.home() / ".config" / "anthropic"        # `ant auth login`
    return cfg.is_dir() and any(cfg.iterdir())


def have_tts() -> bool:
    return FAKE or bool(CARTESIA_API_KEY and CARTESIA_VOICE_ID)


def have_stt() -> bool:
    return FAKE or bool(DEEPGRAM_API_KEY)
