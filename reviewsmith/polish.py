"""Grok step 1: tagline and hero sentence for the mockup (opt-in via XAI_API_KEY).

Only the business name, trade, city and service area are sent, never reviews, phone numbers or emails.
The reply must be schema-shaped JSON within length limits, or the build uses the template copy.

Env vars:
  XAI_API_KEY   enables live calls (billed per token on your xAI account)
  XAI_MODEL     default "grok-4.20-0309-non-reasoning"
  XAI_BASE_URL  default "https://api.x.ai/v1"
"""
from __future__ import annotations

import re
import urllib.error

from . import grok
from .render import city_short, default_copy

DEFAULT_MODEL = grok.DEFAULT_MODEL
MAX_TAGLINE = 80
MAX_SUB = 140

SCHEMA = {
    "type": "object",
    "properties": {"tagline": {"type": "string"}, "hero_sub": {"type": "string"}},
    "required": ["tagline", "hero_sub"],
    "additionalProperties": False,
}
CALL = "copy"

# Words that would claim something the input file never said (customer types, quality, credentials, rank).
BANNED = re.compile(
    r"commercial|business(es)?\b|residential|professional|expert|experienced|trusted|leading|premier|"
    r"quality|\bbest\b|award|licen[cs]ed|insured|certified|guarantee|\d",
    re.I,
)


def enabled() -> bool:
    return grok.enabled()


def _clean(text: str, limit: int) -> str | None:
    t = " ".join(str(text).split()).strip().strip('"').strip()
    if not t or len(t) > limit or "<" in t or ">" in t:
        return None
    return t.rstrip(".")


def build_payload(data: dict) -> dict:
    prompt = (
        "Write copy for a small local business website. Business: "
        f"{data['business_name']} ({data['trade']}) in {city_short(data['city'])}. "
        "Reply with JSON only: {\"tagline\": \"...\", \"hero_sub\": \"...\"}. "
        f"tagline: at most {MAX_TAGLINE} characters, plain and specific, no hype, no claims about awards, "
        "years in business, licensing or prices. "
        f"hero_sub: one sentence, at most {MAX_SUB} characters, mentioning the service area: "
        f"{data['service_area']}. Use only the facts above. Do not invent facts, and do not say who the customers are "
        "(no 'homes' or 'businesses') or how good the work is."
    )
    return grok.json_payload(prompt, "site_copy", SCHEMA, max_tokens=200)


def validate(data: dict, parsed: dict) -> dict | None:
    """Return {'tagline','hero_sub'} if the Grok reply passes the guardrails, else None."""
    tagline = _clean(parsed.get("tagline", ""), MAX_TAGLINE)
    hero_sub = _clean(parsed.get("hero_sub", ""), MAX_SUB)
    if not tagline or not hero_sub:
        return None
    # The business's own name may contain a banned word (e.g. "Pro"), so check the copy without it.
    name = data["business_name"]
    if BANNED.search(tagline.replace(name, "")) or BANNED.search(hero_sub.replace(name, "")):
        return None
    if data.get("tagline"):  # keep a tagline the business already uses publicly
        tagline = default_copy(data)["tagline"]
    return {"tagline": tagline, "hero_sub": hero_sub + "."}


def generate(data: dict, *, request=None) -> tuple[dict, dict] | None:
    """One live call. Returns (parsed_reply, usage) or None on any failure."""
    try:
        return grok.parse_reply((request or grok.request)(build_payload(data)))
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError):
        return None


def polish_copy(data: dict, *, request=None) -> tuple[dict, str]:
    """Return (copy, mode) where mode is 'grok' or 'template'.

    `request` is injectable for tests so no network or spend is needed.
    """
    base = default_copy(data)
    if not enabled():
        return base, "template"
    got = generate(data, request=request)
    if not got:
        return base, "template"
    copy = validate(data, got[0])
    return (copy, "grok") if copy else (base, "template")
