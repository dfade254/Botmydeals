"""Made-up deals for the shopper demo and for offline tests (DEALAGENT_FAKE=1). Store names are
invented on purpose; none is a real dispensary. Dates are days from today, so the demo never goes stale."""
from __future__ import annotations

import datetime as dt

# (store, city, lat, lng)
STORES = {
    "abq1": ("Sample Shop", "Albuquerque", 35.0806, -106.6180),
    "abq2": ("Test Store Two", "Albuquerque", 35.1107, -106.5803),
    "rr": ("Example Dispensary", "Rio Rancho", 35.2328, -106.6630),
    "sf1": ("Sample Shop", "Santa Fe", 35.6870, -105.9378),
    "sf2": ("Demo Greenhouse", "Santa Fe", 35.6672, -105.9645),
    "lc": ("Placeholder Cannabis", "Las Cruces", 32.3199, -106.7637),
    "taos": ("Placeholder Cannabis", "Taos", 36.4072, -105.5731),
    "ros": ("Mock Leaf", "Roswell", 33.3943, -104.5230),
    "farm": ("Mock Leaf", "Farmington", 36.7281, -108.2187),
}

# (store key, kind, title, discount, categories, start in days, end in days, repeat days, fine print, description)
DEALS = [
    ("abq1", "deal", "20% off all eighths", "20% off", ["Flower", "In-store deal"], 0, 6, "", "While supplies last", "Every strain on the shelf, indica to sativa."),
    ("abq1", "deal", "$5 pre-rolls", "$5", ["Pre-rolls", "In-store deal"], 0, 13, "", "Limit 5 per customer", "Single half-gram pre-rolls, house flower."),
    ("abq2", "deal", "BOGO live resin", "BOGO", ["Concentrates"], 0, 3, "", "Equal or lesser value", "Buy one gram of live resin, get one free."),
    ("abq2", "deal", "Wax Wednesday: 25% off concentrates", "25% off", ["Concentrates", "In-store deal"], 0, 27, "Wed", "", "Every Wednesday, all wax, shatter and badder."),
    ("abq2", "deal", "15% off online pickup orders", "15% off", ["Online deal"], 0, 20, "", "Order on our website", "Order ahead and skip the line."),
    ("rr", "deal", "Edibles 2 for $30", "2 for $30", ["In-store deal"], 0, 9, "", "Mix and match 100mg packs", "Gummies and chocolates, any flavor."),
    ("rr", "deal", "Vape carts $20 each", "$20", ["In-store deal"], 0, 5, "", "Half-gram carts", "Full-spectrum vape carts in six strains."),
    ("rr", "event", "Raffle: win a $100 gift card", "", ["Raffles", "Gift card"], 1, 1, "", "21+ with valid ID", "One entry with any purchase, drawing at 5pm."),
    ("sf1", "deal", "Ounce special: $99 shake", "$99", ["Flower"], 0, 10, "", "While supplies last", "Mixed-strain shake, great for rolling."),
    ("sf1", "deal", "Weekend pre-roll packs 30% off", "30% off", ["Pre-rolls"], 0, 20, "Sat,Sun", "", "Five-packs, every Saturday and Sunday."),
    ("sf2", "deal", "Buy a $50 gift card, get $10 free", "$10 bonus", ["Gift card"], 0, 30, "", "Bonus card good for 30 days", "Easy gift, works at both registers."),
    ("sf2", "event", "Local glass pop-up", "", ["In-store deal"], 2, 2, "", "21+ with valid ID", "Meet local glassblowers, 1 to 5pm."),
    ("lc", "deal", "10% off everything for first-time customers", "10% off", ["In-store deal"], 0, 30, "", "Show valid ID", "Welcome deal for your first visit."),
    ("lc", "deal", "Flower happy hour 4 to 6pm", "15% off", ["Flower", "In-store deal"], 0, 13, "", "4 to 6pm daily", "Fifteen percent off all flower during happy hour."),
    ("taos", "deal", "Concentrate grams $25", "$25", ["Concentrates"], 0, 7, "", "Limit 3", "Rosin and badder, all strains."),
    ("ros", "deal", "Pre-roll Friday: 2 for $10", "2 for $10", ["Pre-rolls"], 0, 27, "Fri", "", "Every Friday."),
    ("ros", "event", "Customer appreciation raffle", "", ["Raffles"], 3, 3, "", "21+ with valid ID", "Prizes every hour from noon to 6pm."),
    ("farm", "deal", "20% off online orders over $50", "20% off", ["Online deal"], 0, 14, "", "Online only", "Order online, pick up in store."),
]


def deals(today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    out = []
    for i, (k, kind, title, disc, cats, s, e, rep, fine, desc) in enumerate(DEALS):
        store, city, lat, lng = STORES[k]
        out.append({"id": f"sample{i + 1}", "kind": kind, "title": title, "discount": disc, "description": desc,
                    "fine_print": fine, "brand": "", "categories": cats, "store_name": store, "city": city,
                    "lat": lat, "lng": lng, "starts_at": (today + dt.timedelta(days=s)).isoformat(),
                    "ends_at": (today + dt.timedelta(days=e)).isoformat(), "repeat_days": rep, "image": "",
                    "url": "", "status": "Live"})
    return out


def for_demo() -> list[dict]:
    """The same deals with dates as day offsets, for the in-page demo to turn into real dates."""
    return [{"store": STORES[k][0], "city": STORES[k][1], "lat": STORES[k][2], "lng": STORES[k][3], "kind": kind, "title": t,
             "discount": d, "categories": c, "start": s, "end": e, "repeat_days": r, "fine_print": f, "description": desc}
            for k, kind, t, d, c, s, e, r, f, desc in DEALS]
