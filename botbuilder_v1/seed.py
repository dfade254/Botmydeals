"""Create three demo bots (sales, course, webinar) from one portrait.

    python -m botbuilder.seed path/to/portrait.png
Prints each bot's visitor link and private edit link.
"""
from __future__ import annotations

import sys
import uuid

import cv2

from avatar_engine.face import build_avatar
from avatar_engine.server import _save

from . import db

ABOUT = ("Northwind Coaching helps freelance designers get steady clients. The founder ran a design studio for ten years. "
         "The program is online and works for any time zone.")
OFFER = ("The Steady Clients program is six weeks and costs 499 dollars. It includes weekly live group calls, outreach templates, "
         "a private community and a 30-day money-back guarantee.")
FAQ = [{"q": "How much time does it take each week?", "a": "About three hours a week: one live call and a couple of hours of practice."},
       {"q": "Do I need a portfolio first?", "a": "No. Week one helps you put together a simple portfolio from work you already have."},
       {"q": "Is there a refund?", "a": "Yes. If it isn't for you, ask within 30 days for a full refund."},
       {"q": "When does it start?", "a": "A new group starts on the first Monday of every month."}]
STEPS = [{"title": "Why work comes in waves", "body": "Most freelancers rely on referrals. Referrals arrive in bursts, so income swings from busy to empty. The fix is a small system you run every week, busy or not."},
         {"title": "The three channels", "body": "Pick one outbound channel, one content channel and one partner channel. Outbound brings work this month, content brings work next quarter, partners bring the biggest projects."},
         {"title": "The weekly hour", "body": "Block one hour every Monday. Send five personal notes, publish one short post and check in with one partner. Track replies in a simple sheet."},
         {"title": "Pricing with confidence", "body": "Quote by project, not by hour. Offer three options so the client chooses how much, not whether. Most pick the middle one."}]


def main(image_path: str) -> None:
    img = cv2.imread(image_path)
    if img is None:
        sys.exit(f"can't read {image_path}")
    av = build_avatar(img)
    avatar_id = uuid.uuid4().hex
    _save(avatar_id, av)
    common = dict(business="Northwind Coaching", avatar_id=avatar_id, checkout_url="https://example.com/checkout")
    made = [
        db.create_bot(type="sales", name="Maya", content={"about": ABOUT, "offer": OFFER, "faq": FAQ, "slides": [], "lessons": []}, **common),
        db.create_bot(type="course", name="Maya", content={"about": ABOUT, "offer": OFFER, "faq": FAQ, "slides": STEPS, "lessons": STEPS}, **common),
        db.create_bot(type="webinar", name="Maya", content={"about": ABOUT, "offer": OFFER, "faq": FAQ, "slides": STEPS, "lessons": []}, plan="starter", **common),
    ]
    for bot, token in made:
        print(f"{bot.type:8s} visitor: /talk/{bot.slug}    owner: /edit/{bot.slug}#t={token}")


if __name__ == "__main__":
    main(sys.argv[1])
