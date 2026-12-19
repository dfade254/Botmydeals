"""Builds the two demo pages from the real panel (dealagent/panel.html) plus the pretend server (mock.js).

    python dealagent/demo/build.py

- dispohype-voice-posting-demo.html: the store version (deals and events), one file to download.
- dispohype-brand-demo.html: the brand version (featured products), one file to download.
- claude-page.html, claude-brand-page.html: the same pages as Claude artifacts.
Edit panel.html or mock.js, never the built files.
"""
from __future__ import annotations

import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PANEL = HERE.parent / "panel.html"
NM = HERE.parent / "data" / "nm_dispensaries.json"      # New Mexico's licensed dispensaries, for the brand demo
ONLINE = "https://claude.ai/artifact/4RepZhZvzEVff9SVHqf9ps"
ONLINE_BRAND = "https://claude.ai/artifact/DXXF8cKjwV5NYgWXeVZHo5"
ONLINE_FINDER = "https://claude.ai/artifact/GZqa3HNTtGi6Y66stG5dB4"
BANNER = ('<div style="background:#28f860;color:#031a09;text-align:center;font:800 12px Inter,system-ui,sans-serif;'
          'letter-spacing:.12em;text-transform:uppercase;padding:8px 12px">'
          '{text}</div>\n')
SEARCH_BRAND = ('<meta name="claude:search" content="A phone-sized demo of DispoHype voice posting for cannabis brands. Tap the mic '
                'or type a product, and the assistant asks for its type, a description and where to buy it from a list of New Mexico dispensaries, '
                'filling in an editable product card with a photo, then features it when you say yes. Dark black and neon green.">')
SEARCH_FINDER = ('<meta name="claude:search" content="A phone-sized demo of DispoHype deal search for shoppers. Tap the mic or type '
                 'what you want, like flower deals in Albuquerque or pre-rolls near me, and matching coupons appear with filter chips '
                 'you can tap. Sample stores only. Dark black and neon green.">')
SEARCH = ('<meta name="claude:search" content="A phone-sized demo of DispoHype voice posting for dispensaries. Tap the mic '
          'or type a deal, and the assistant asks for a description, fine print and when it expires, filling in an '
          'editable deal card as you answer, then posts it when you say yes. Dark black and neon green, like a voice assistant.">')
# Keeps typed text across a reload of the artifact (standard snippet from the artifact guide).
HOT = r"""<script type="module">const h=self.claude?.hot,$=i=>document.getElementById(i),v=e=>/checkbox|radio/.test(e.type)?e.checked:e.value,was={},t={},L=new Promise(r=>addEventListener('DOMContentLoaded',r)).then(()=>document.querySelectorAll('input,textarea,select').forEach(e=>{if(/^[cr]|-o/.test(e.type)||!/[^a-z](file|select-m.*|pass(wd|words?|code|phrase|port)?|pwd|[a-z]*(secret|token)|(api|private)[\W_]*keys?|cc(n.*)?|(credit|debit)?card(n.*)?|cv[vc]|security[\W_]*(code|num.*)|ssn|iban|pin(code)?|t?otp|(account|routing)[\W_]*n(um(ber)?|o)|one-time)[^a-z]/i.test(['',e.type,e.id,e.name,e.autocomplete,e.ariaLabel,e.placeholder,e.labels?.[0]?.textContent,''].join().replace(/[A-Z]+/g,c=>' '+c)))was[e.id]=v(e)}));let n=0;for(const x of['keydown','pointerdown'])addEventListener(x,e=>e.isTrusted&&(n=0),true);addEventListener('input',e=>{t[e.target.id]=1;h?.snapshot(()=>({_:Object.keys(t).filter(i=>i in was&&$(i)).map(i=>[i,was[i],v($(i))]),n:n+1}))},true);h?.ready(async d=>{await L;if((n=d.n|0)<9)d._?.forEach(([i,a,b])=>{const e=$(i),c=e&&v(e);if(e&&was[i]===a&&c!==b)if(b===!!b)e.click();else if(e.value=b,e.value!==b)e.value=c;else for(const x of['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))})})</script>
"""


def once(s: str, old: str, new: str) -> str:
    assert s.count(old) == 1, f"panel.html changed: can't find {old[:60]!r}"
    return s.replace(old, new)


def build_one(mock: str, out: str, page: str, online: str, title: str, banner: str, search: str, mode: str = "") -> None:
    panel = PANEL.read_text()
    attrs = f' data-online="{online}"' + (f' data-mode="{mode}"' if mode else "")
    demo = once(panel, '<html lang="en">', f'<html lang="en"{attrs}>')
    demo = once(demo, "<title>Post a deal · DispoHype</title>", f"<title>{title} · DispoHype (demo)</title>")
    demo = once(demo, "<body>\n", "<body>\n" + BANNER.replace("{text}", banner))
    data = f"window.__NM_DISPENSARIES = {NM.read_text().strip()};\n" if mode == "brand" and NM.exists() else ""
    if mode == "shopper":
        import json, sys
        sys.path.insert(0, str(HERE.parent.parent))
        from dealagent import samples
        data = f"window.__SAMPLE_DEALS = {json.dumps(samples.for_demo())};\n"
    demo = once(demo, "<script>\n(() => {", "<script>\n" + data + (HERE / mock).read_text() + "</script>\n<script>\n(() => {")
    (HERE / out).write_text(demo)
    art = once(demo, f"<title>{title} · DispoHype (demo)</title>", f"<title>{title} · DispoHype demo</title>\n" + search)
    i = art.rindex("</body>")
    (HERE / page).write_text(art[:i] + HOT + art[i:])


def build() -> None:
    build_one("mock.js", "dispohype-voice-posting-demo.html", "claude-page.html", ONLINE, "Post a deal",
              "Demo · tap the mic or type “20% off all Stiiizy pods”", SEARCH)
    build_one("mock-brand.js", "dispohype-brand-demo.html", "claude-brand-page.html", ONLINE_BRAND, "Feature a product",
              "Brand demo · tap the mic or type “Blue Dream 1 gram pod, 85% THC”", SEARCH_BRAND, "brand")
    build_one("mock-shopper.js", "dispohype-deal-finder-demo.html", "claude-finder-page.html", ONLINE_FINDER, "Find a deal",
              "Shopper demo · sample stores · try “flower deals in Albuquerque”", SEARCH_FINDER, "shopper")


if __name__ == "__main__":
    build()
    print("built the store, brand and shopper demo pages")
