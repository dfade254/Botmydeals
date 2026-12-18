"""Settings, all from the environment. Secrets never go in code or in the repo."""
from __future__ import annotations

import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("BOTBUILDER_DATA", ROOT / "data" / "botbuilder"))
PAGE_TEMPLATE = ROOT / "web_demo" / "index.template.html"
DEFAULT_AVATAR = ROOT / "web_demo" / "avatar.json"
AVATAR_LIBRARY = ROOT / "web_demo" / "avatars"          # tools/add_avatar.py adds hosts here

# Claude answers the questions the script can't. Opus 5.5 gives the best answers;
# the script, FAQ and recordings still handle most of the talking at no cost.
MODEL = os.environ.get("BOTBUILDER_MODEL", "claude-opus-5-5")
# How hard Claude thinks before answering: low, medium, high. Low keeps spoken answers quick.
EFFORT = os.environ.get("BOTBUILDER_EFFORT", "low")
if EFFORT not in ("low", "medium", "high", "xhigh", "max"):
    EFFORT = "low"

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
    # Claude, per token, by model. A declined answer can be finished by a fallback model.
    "models": {
        "claude-opus-5-5": {"in": 4 / 1e6, "out": 20 / 1e6, "cache_read": 0.20 / 1e6, "cache_write": 5 / 1e6},
        "claude-sonnet-5-5": {"in": 2 / 1e6, "out": 10 / 1e6, "cache_read": 0.10 / 1e6, "cache_write": 2.5 / 1e6},
        "claude-haiku-5-5": {"in": 0.10 / 1e6, "out": 0.50 / 1e6, "cache_read": 0.01 / 1e6, "cache_write": 0.125 / 1e6},
    },
    # Any other model (such as a fallback): priced like the older Opus models, to stay on the safe side.
    "other_model": {"in": 5 / 1e6, "out": 25 / 1e6, "cache_read": 0.50 / 1e6, "cache_write": 6.25 / 1e6},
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
