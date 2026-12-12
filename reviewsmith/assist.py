"""Grok step 2 (opt-in, --grok-pitch): read the customer reviews and help write the pitch.

Grok does two things here:
  1. opener:  one personal sentence for the start of the outreach message, specific to the trade and
              services, so the pitch does not read like a template.
  2. themes:  up to 3 short labels for what customers keep mentioning, each tied to one review.

This step sends the business name, trade, city, services and the review quotes already in your input
file to the xAI API. Use it only with reviews you are allowed to use (the checked-in examples are fictional).

Grok never rewrites a review. It never produces a number, a quotation, an award, a licence claim or a
price: validate() rejects any reply that does, and themes must be grounded in the review they cite.
"""
from __future__ import annotations

import re
import urllib.error

from . import grok
from .render import city_short

MAX_OPENER = 200
MAX_THEME = 32
MAX_THEMES = 3
CALL = "pitch_assist"

SCHEMA = {
    "type": "object",
    "properties": {
        "opener": {"type": "string"},
        "themes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"label": {"type": "string"}, "review_index": {"type": "integer"}},
                "required": ["label", "review_index"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["opener", "themes"],
    "additionalProperties": False,
}

# Claims a mockup pitch must never make on a business's behalf.
BANNED = re.compile(
    r"guarantee|\bbest\b|#1|number one|award|licen[cs]ed|insured|bonded|certified|cheapest|top[- ]rated|"
    r"\bvoted\b|\byears?\b|\bfree\b|\bonly\b",
    re.I,
)
QUOTES = '"“”«»'


def enabled() -> bool:
    return grok.enabled()


def build_payload(data: dict) -> dict:
    reviews = "\n".join(f"[{i}] {rv['quote']}" for i, rv in enumerate(data["reviews"]))
    prompt = (
        "You help a freelance web designer write a short, honest outreach message to a small local business. "
        f"Business: {data['business_name']} ({data['trade']}) in {city_short(data['city'])}. "
        f"Services: {'; '.join(data['services'])}.\nCustomer reviews, numbered:\n{reviews}\n\n"
        "Reply with JSON only: {\"opener\": \"...\", \"themes\": [{\"label\": \"...\", \"review_index\": 0}]}.\n"
        f"opener: ONE warm, specific sentence (at most {MAX_OPENER} characters) saying what you noticed customers "
        "appreciate about this business. No digits, no quotation marks, no claims about awards, licences, "
        "years in business, prices or rankings, no exclamation marks.\n"
        f"themes: 1 to {MAX_THEMES} labels (at most {MAX_THEME} characters each, no digits) for things customers "
        "mention. Each label is a short title-case noun phrase of 2 to 4 words, like 'Clear communication'. "
        "Each label must be supported by the review whose number you give in review_index and must reuse "
        "at least one word that appears in that review."
    )
    return grok.json_payload(prompt, "pitch_assist", SCHEMA, max_tokens=300)


def _clean(text: str, limit: int) -> str | None:
    t = " ".join(str(text).split()).strip()
    if not t or len(t) > limit or "<" in t or ">" in t or any(c.isdigit() for c in t):
        return None
    if any(c in t for c in QUOTES) or BANNED.search(t):
        return None
    return t


def _grounded(label: str, quote: str) -> bool:
    """A theme must share at least one 5+ letter word stem with the review it cites."""
    q = quote.lower()
    return any(w[:5] in q for w in re.findall(r"[a-z]{5,}", label.lower()))


def validate(data: dict, parsed: dict) -> dict | None:
    """Return {'opener': str, 'themes': [{'label','review_index'}]} or None if the opener fails."""
    opener = _clean(parsed.get("opener", ""), MAX_OPENER)
    if not opener or "!" in opener:
        return None
    if not opener.endswith((".", "?")):
        opener += "."
    themes, used = [], set()
    n = len(data["reviews"])
    for t in parsed.get("themes") or []:
        if not isinstance(t, dict):
            continue
        label = _clean(t.get("label", ""), MAX_THEME)
        idx = t.get("review_index")
        if not label or not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx < n or idx in used:
            continue
        if not _grounded(label, data["reviews"][idx]["quote"]):
            continue
        used.add(idx)
        themes.append({"label": label, "review_index": idx})
    return {"opener": opener, "themes": themes[:MAX_THEMES]}


def generate(data: dict, *, request=None) -> tuple[dict, dict] | None:
    try:
        return grok.parse_reply((request or grok.request)(build_payload(data)))
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError):
        return None
