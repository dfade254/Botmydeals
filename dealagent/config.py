"""Settings for the deal agent, all from the environment. Secrets never go in code or in the repo."""
from __future__ import annotations

import os
import pathlib

DATA = pathlib.Path(os.environ.get("DEALAGENT_DATA", pathlib.Path(__file__).resolve().parent.parent / "data" / "dealagent"))

# Claude turns what the budtender said into posts. Low effort keeps the reply quick.
MODEL = os.environ.get("DEALAGENT_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("DEALAGENT_EFFORT", "low")
if EFFORT not in ("low", "medium", "high", "xhigh", "max"):
    EFFORT = "low"

# Bubble -> this service: Bubble's API Connector sends this key to start a session. Keep it private in Bubble.
API_KEY = os.environ.get("DEALAGENT_API_KEY", "")
# Signs the short-lived session links. Any long random string; changing it logs every open panel out.
SESSION_SECRET = os.environ.get("DEALAGENT_SESSION_SECRET", "")
SESSION_HOURS = float(os.environ.get("DEALAGENT_SESSION_HOURS", "12"))

# This service -> Bubble: the backend workflow that creates a post, and a Bubble API token (Settings > API).
#   live: https://dispohype.com/api/1.1/wf      test: https://dispohype.com/version-test/api/1.1/wf
BUBBLE_WF_BASE = os.environ.get("BUBBLE_WF_BASE", "").rstrip("/")
BUBBLE_WF_NAME = os.environ.get("BUBBLE_WF_NAME", "dealagent_create_post")
BUBBLE_WF_PRODUCT = os.environ.get("BUBBLE_WF_PRODUCT", "dealagent_create_product")   # brands' featured products
BUBBLE_API_TOKEN = os.environ.get("BUBBLE_API_TOKEN", "")
# Shoppers: live deals are read through Bubble's Data API (.../api/1.1/obj), and each coupon links to the deal's page.
BUBBLE_DATA_BASE = os.environ.get("BUBBLE_DATA_BASE", BUBBLE_WF_BASE[:-3] + "/obj" if BUBBLE_WF_BASE.endswith("/wf") else "").rstrip("/")
BUBBLE_DEAL_TYPE = os.environ.get("BUBBLE_DEAL_TYPE", "post")
DEAL_URL = os.environ.get("DEAL_URL", "https://dispohype.com/deal/{id}")

# Pages allowed to show the panel in an iframe.
EMBED_ORIGINS = os.environ.get("DEALAGENT_EMBED_ORIGINS",
                               "https://dispohype.com https://*.dispohype.com https://*.bubbleapps.io")
DEFAULT_TZ = os.environ.get("DEALAGENT_DEFAULT_TZ", "America/Los_Angeles")

# Listening: phones record a clip and Deepgram transcribes it. Without a key, the browser's own
# speech recognition is used where it exists (Chrome, Edge, Safari), and typing always works.
DEEPGRAM_API_KEY = os.environ.get("DEEPGRAM_API_KEY", "")

# Spending caps in US dollars per calendar month. When one is reached, the agent pauses.
STORE_MONTHLY_USD = float(os.environ.get("STORE_MONTHLY_USD", "10"))
GLOBAL_MONTHLY_USD = float(os.environ.get("GLOBAL_MONTHLY_USD", "150"))
SHOPPER_MONTHLY_USD = float(os.environ.get("SHOPPER_MONTHLY_USD", "50"))   # all shoppers' questions together
SHOPPER_TZ = os.environ.get("SHOPPER_TZ", "America/Denver")   # where the deals are: New Mexico
PRICE = {
    "models": {
        "claude-opus-5-5": {"in": 4 / 1e6, "out": 20 / 1e6},
        "claude-sonnet-5-5": {"in": 2 / 1e6, "out": 10 / 1e6},
        "claude-haiku-5-5": {"in": 0.10 / 1e6, "out": 0.50 / 1e6},
    },
    "other_model": {"in": 5 / 1e6, "out": 25 / 1e6},     # a fallback model: priced on the safe side
    "stt_sec": 0.0077 / 60,                               # Deepgram Nova-3 pay as you go
}

TRUST_PROXY = os.environ.get("TRUST_PROXY", "") == "1"
# Offline stand-ins for tests and demos: no Claude, no Deepgram, no Bubble calls, nothing billed.
FAKE = os.environ.get("DEALAGENT_FAKE", "") == "1"


def have_stt() -> bool:
    return FAKE or bool(DEEPGRAM_API_KEY)


def have_bubble() -> bool:
    return FAKE or bool(BUBBLE_WF_BASE and BUBBLE_API_TOKEN)
