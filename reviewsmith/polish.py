"""Optional copy polish through the xAI (Grok) API.

Off unless the XAI_API_KEY environment variable is set. Only the tagline and one hero sentence are
sent (plus the business name, trade and city), never the customer reviews, and the reply is checked
before use. Any failure falls back to the deterministic template copy, so builds never break.

Env vars:
  XAI_API_KEY   enables the step (a real key spends real tokens, a few hundred per business)
  XAI_MODEL     default "grok-4.7"
  XAI_BASE_URL  default "https://api.x.ai/v1"
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .render import city_short, default_copy

DEFAULT_MODEL = "grok-4.7"
DEFAULT_BASE = "https://api.x.ai/v1"
MAX_TAGLINE = 80
MAX_SUB = 140


def enabled() -> bool:
    return bool(os.environ.get("XAI_API_KEY", "").strip())


def _clean(text: str, limit: int) -> str | None:
    t = " ".join(str(text).split()).strip().strip('"').strip()
    if not t or len(t) > limit or "<" in t or ">" in t:
        return None
    return t.rstrip(".")


def _request(payload: dict, timeout: int = 30) -> dict:
    base = os.environ.get("XAI_BASE_URL", DEFAULT_BASE).rstrip("/")
    req = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["XAI_API_KEY"].strip(),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https endpoint)
        return json.load(resp)


def polish_copy(data: dict, *, request=_request) -> tuple[dict, str]:
    """Return (copy, mode) where mode is 'grok' or 'template'.

    `request` is injectable for tests so no network or spend is needed.
    """
    base = default_copy(data)
    if not enabled():
        return base, "template"

    prompt = (
        "Write copy for a small local business website. Business: "
        f"{data['business_name']} ({data['trade']}) in {city_short(data['city'])}. "
        "Reply with JSON only: {\"tagline\": \"...\", \"hero_sub\": \"...\"}. "
        f"tagline: at most {MAX_TAGLINE} characters, plain and specific, no hype, no claims about awards, "
        "years in business, licensing or prices. "
        f"hero_sub: one sentence, at most {MAX_SUB} characters, mentioning the service area: "
        f"{data['service_area']}. Do not invent facts."
    )
    payload = {
        "model": os.environ.get("XAI_MODEL", DEFAULT_MODEL),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 200,
    }
    try:
        reply = request(payload)
        content = reply["choices"][0]["message"]["content"]
        start, end = content.find("{"), content.rfind("}")
        parsed = json.loads(content[start : end + 1])
        tagline = _clean(parsed.get("tagline", ""), MAX_TAGLINE)
        hero_sub = _clean(parsed.get("hero_sub", ""), MAX_SUB)
        if not tagline or not hero_sub:
            return base, "template"
        if data.get("tagline"):  # keep a tagline the business already uses publicly
            tagline = base["tagline"]
        return {"tagline": tagline, "hero_sub": hero_sub + "."}, "grok"
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError):
        return base, "template"
