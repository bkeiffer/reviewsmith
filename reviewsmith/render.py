"""Render one business.json into a single self-contained, branded HTML page."""
from __future__ import annotations

import base64
import html
import mimetypes
import re
from pathlib import Path

E = html.escape

DEFAULT_COLORS = {"primary": "#0b5d8a", "accent": "#f2a900"}


# ---------- small helpers (also used by pitch.py) ----------

def city_short(city: str) -> str:
    """'Phoenix (85041)' -> 'Phoenix'."""
    return re.sub(r"\s*\(.*?\)", "", city).strip()


def tel_digits(phone: str) -> str:
    return re.sub(r"\D", "", phone)


def stars(value: float) -> str:
    full = int(round(value))
    return "★" * full + "☆" * (5 - full)


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lum(hex_color: str) -> float:
    def ch(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _rgb(hex_color)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def readable_on(hex_color: str) -> str:
    """Pick white or near-black text for a given background."""
    return "#ffffff" if _lum(hex_color) < 0.40 else "#0b1f33"


def tint(hex_color: str, amount: float = 0.92) -> str:
    """Mix a colour toward white; used when a soft background isn't supplied."""
    r, g, b = _rgb(hex_color)
    mix = lambda c: int(round(c + (255 - c) * amount))
    return "#{:02x}{:02x}{:02x}".format(mix(r), mix(g), mix(b))


def palette(data: dict) -> dict:
    colors = (data.get("brand") or {}).get("colors") or {}
    primary = colors.get("primary", DEFAULT_COLORS["primary"])
    return {
        "primary": primary,
        "soft": colors.get("soft") or tint(primary),
        "accent": colors.get("accent") or DEFAULT_COLORS["accent"],
        "on_primary": readable_on(primary),
        "on_accent": readable_on(colors.get("accent") or DEFAULT_COLORS["accent"]),
    }


def logo_data_uri(data: dict, base_dir: Path | None) -> str | None:
    logo = (data.get("brand") or {}).get("logo")
    if not logo or base_dir is None:
        return None
    p = (Path(base_dir) / logo).resolve()
    if not p.is_file():
        return None
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def show_rating(data: dict, min_rating: float) -> bool:
    r = data.get("rating")
    return bool(r) and r["value"] >= min_rating


def default_copy(data: dict) -> dict:
    """Deterministic copy used when no Grok polish is available."""
    city = city_short(data["city"])
    tagline = data.get("tagline") or f"Reliable {data['trade']} in {city}"
    hero_sub = f"Serving {data['service_area']}."
    return {"tagline": tagline, "hero_sub": hero_sub}


# ---------- the page ----------

CSS = """
:root{--pri:%(primary)s;--soft:%(soft)s;--acc:%(accent)s;--onpri:%(on_primary)s;--onacc:%(on_accent)s;--ink:#13202d;--mut:#5b6b7d}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:#fff}
a{color:var(--pri)}
.ribbon{background:#10243a;color:#e8f0f8;font-size:13px;text-align:center;padding:8px 14px}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 20px;border-bottom:1px solid #e3e9ef;background:#fff;position:sticky;top:0;z-index:5}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:19px;color:var(--pri);text-decoration:none}
.brand img{height:44px;width:auto;max-width:120px;object-fit:contain;border-radius:8px}
.mark{height:40px;width:40px;border-radius:50%%;background:var(--pri);color:var(--onpri);display:grid;place-items:center;font-size:18px}
.btn{display:inline-block;background:var(--acc);color:var(--onacc);font-weight:700;text-decoration:none;padding:11px 18px;border-radius:999px;border:0;cursor:pointer;font:inherit;font-weight:700}
.btn.alt{background:transparent;color:inherit;border:2px solid currentColor}
.hero{background:linear-gradient(135deg,var(--pri),color-mix(in srgb,var(--pri) 70%%,#000));color:var(--onpri);padding:56px 20px 48px;text-align:center}
.hero h1{margin:0 0 10px;font-size:clamp(30px,6vw,46px);line-height:1.1}
.hero p{margin:0 auto 20px;max-width:640px;font-size:18px;opacity:.95}
.badge{display:inline-block;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.4);padding:6px 14px;border-radius:999px;margin-bottom:16px;font-size:15px}
.st{color:var(--acc);letter-spacing:1px}
.cta{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
.hero .btn.alt{color:var(--onpri)}
main{max-width:860px;margin:0 auto;padding:12px 20px 40px}
section{padding:26px 0;border-bottom:1px solid #eef2f6}
h2{margin:0 0 14px;font-size:24px;color:var(--pri)}
ul.svc{list-style:none;padding:0;margin:0;display:grid;gap:10px}
ul.svc li{background:var(--soft);border-left:5px solid var(--acc);padding:12px 14px;border-radius:10px;font-weight:600}
.rev{margin:0 0 12px;background:#fff;border:1px solid #e1e8ef;border-left:5px solid var(--acc);border-radius:12px;padding:14px 16px}
.rev blockquote{margin:4px 0 8px;font-size:17px}
.rev figcaption{font-size:13px;color:var(--mut)}
.themes{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px;padding:0;list-style:none}
.themes li{background:var(--soft);color:var(--pri);font-weight:700;font-size:14px;padding:6px 12px;border-radius:999px}
.fine{font-size:12px;color:var(--mut);margin:8px 0 0}
ul.info{list-style:none;padding:0;margin:0}
ul.info li{padding:8px 0;border-bottom:1px dashed #e2e8ef}
ul.info b{display:inline-block;min-width:104px;color:var(--pri)}
form{display:grid;gap:10px}
input,textarea{font:inherit;padding:12px;border:1px solid #cdd6df;border-radius:10px;width:100%%}
footer{background:#0b1f33;color:#c9d6e3;padding:22px 18px;text-align:center;font-size:13px}
footer a{color:#fff}
@media(min-width:700px){ul.svc{grid-template-columns:1fr 1fr}}
"""


def render_site(
    data: dict,
    *,
    copy: dict | None = None,
    base_dir: Path | None = None,
    maker: str = "Reviewsmith",
    min_rating: float = 4.0,
) -> str:
    """Return a complete HTML document for one business."""
    copy = {**default_copy(data), **(copy or {})}
    pal = palette(data)
    name = data["business_name"]
    tel = tel_digits(data["phone"])
    logo = logo_data_uri(data, base_dir)

    if logo:
        brand = f'<a class="brand" href="#top"><img src="{logo}" alt="{E(name)} logo"><span>{E(name)}</span></a>'
    else:
        initial = E(name.strip()[:1].upper())
        brand = f'<a class="brand" href="#top"><span class="mark">{initial}</span><span>{E(name)}</span></a>'

    r = data.get("rating")
    badge = ""
    if show_rating(data, min_rating):
        badge = (
            f'<div class="badge"><span class="st">{stars(r["value"])}</span> '
            f'<b>{r["value"]}</b> on {E(r["source"])} · {r["count"]} reviews</div>'
        )

    services = "".join(f"<li>{E(s)}</li>" for s in data["services"])

    review_items = []
    for rv in data["reviews"]:
        meta = f"{E(rv['name'])} · {E(rv['source'])}"
        if rv.get("date"):
            meta += f" · {E(rv['date'])}"
        review_items.append(
            f'<figure class="rev"><blockquote>“{E(rv["quote"])}”</blockquote><figcaption>{meta}</figcaption></figure>'
        )
    src_note = "Quoted as written from public customer reviews"
    if r:
        src_note += f' on <a href="{E(r["url"])}">{E(r["source"])}</a>'
    themes = copy.get("themes") or []
    themes_html = ""
    if themes:
        chips = "".join(f"<li>{E(t['label'])}</li>" for t in themes)
        themes_html = f'<ul class="themes" aria-label="Themes in the reviews">{chips}</ul>'
    reviews_html = f'<section id="reviews"><h2>What customers say</h2>{themes_html}{"".join(review_items)}<p class="fine">{src_note}.</p></section>'

    info = []
    if data.get("address"):
        info.append(f"<li><b>Location</b> {E(data['address'])}</li>")
    if data.get("hours"):
        info.append(f"<li><b>Hours</b> {E(data['hours'])}</li>")
    info.append(f"<li><b>Service area</b> {E(data['service_area'])}</li>")
    info.append(f'<li><b>Phone</b> <a href="tel:{tel}">{E(data["phone"])}</a></li>')
    if data.get("public_email"):
        info.append(f'<li><b>Email</b> <a href="mailto:{E(data["public_email"])}">{E(data["public_email"])}</a></li>')

    grok_note = ""
    if copy.get("grok_model"):
        grok_note = f" Tagline{' and review themes' if themes else ''} drafted by Grok ({E(copy['grok_model'])}){' as saved sample output' if copy.get('grok_sample') else ''}."
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{E(name)} | {E(copy['tagline'])} (preview)</title>
<style>{CSS % pal}</style></head><body id="top">
<div class="ribbon">Preview mockup, not a live site. Made for {E(name)} by {E(maker)}. Details and reviews come from public listings.</div>
<header>{brand}<a class="btn" href="tel:{tel}">Call {E(data['phone'])}</a></header>
<div class="hero">{badge}<h1>{E(name)}</h1><p>{E(copy['tagline'])}. {E(copy['hero_sub'])}</p>
<div class="cta"><a class="btn" href="tel:{tel}">Call now</a><a class="btn alt" href="sms:{tel}">Text us</a></div></div>
<main>
<section id="services"><h2>Services</h2><ul class="svc">{services}</ul></section>
{reviews_html}
<section id="quote"><h2>Get a free quote</h2>
<form onsubmit="return false"><input placeholder="Your name" aria-label="Your name"><input placeholder="Phone or email" aria-label="Phone or email"><textarea rows="3" placeholder="What does your {E(data['trade'])} need?" aria-label="Details"></textarea><a class="btn" href="tel:{tel}" style="text-align:center">Request a quote</a></form>
<p class="fine">Preview only. The form is not connected.</p></section>
<section id="find"><h2>Find us</h2><ul class="info">{''.join(info)}</ul></section>
</main>
<footer>© {E(name)} · Preview built from public information. Nothing here is endorsed by {E(name)} until they approve it.{grok_note}</footer>
</body></html>"""
    return doc
