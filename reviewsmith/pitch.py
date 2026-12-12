"""Build a short, honest pitch (chat message, SMS, email) that points at the preview."""
from __future__ import annotations

from dataclasses import dataclass

from .render import city_short, show_rating


@dataclass
class PitchOptions:
    sender_name: str = "[YOUR NAME]"
    sender_phone: str = "[YOUR PHONE]"
    mailing_address: str = "[YOUR MAILING ADDRESS]"  # required in commercial email (CAN-SPAM)
    preview_link: str = "[PREVIEW LINK]"
    price: int = 399
    turnaround_days: int = 2
    min_rating: float = 4.0


def featured_review(data: dict) -> dict:
    """Pick the review to quote: the shortest one under 170 characters, else the shortest overall.

    Deterministic, and it only ever returns a review that is already in the input file.
    """
    reviews = data["reviews"]
    short = [r for r in reviews if len(r["quote"]) <= 170]
    pool = short or reviews
    return min(pool, key=lambda r: len(r["quote"]))


def build_pitch(data: dict, opt: PitchOptions | None = None, opener: str | None = None) -> dict:
    """Return {'chat':..., 'sms':..., 'email_subject':..., 'email_body':..., 'review_used':...}.

    `opener` is an optional validated one-sentence intro drafted by Grok (see assist.py).
    """
    opt = opt or PitchOptions()
    name = data["business_name"]
    rv = featured_review(data)
    quote = f"“{rv['quote']}” ({rv['name']}, {rv['source']})"
    r = data.get("rating")
    rating_bit = ""
    if r and show_rating(data, opt.min_rating):
        rating_bit = f"{r['value']} stars on {r['source']} ({r['count']} reviews). "
    price = f"${opt.price}"
    city = city_short(data["city"])

    lead = f"{opener} " if opener else ""
    chat = (
        f"Hi {name} team, {opt.sender_name} here, a local web designer. {lead}I made a one-page website preview "
        f"for {name} from your public info and reviews: {opt.preview_link} (preview only, not live). "
        f"{rating_bit}A customer wrote: {quote}. "
        f"If you like it, I can build the real version with your logo and photos for {price} one time, "
        f"first draft in {opt.turnaround_days} days, no contract. Happy to change anything first. "
        f"Not interested? Just say so and I won't message again. -{opt.sender_name}"
    )

    sms = (
        f"Hi, {opt.sender_name} here. I made a free website preview for {name} using your real public reviews: "
        f"{opt.preview_link} Preview only. A live site is {price} one time. "
        f"Reply STOP and I won't text again. -{opt.sender_name} {opt.sender_phone}"
    )

    subject = f"A website preview for {name}"
    body = (
        f"Hi {name} team,\n\n"
        f"{lead}I built a one-page website preview for {name} in {city} using your public details and real customer reviews. "
        f"{rating_bit}A customer wrote: {quote}.\n\n"
        f"Preview (not live): {opt.preview_link}\n\n"
        f"If you like it, I can build the real version with your logo, photos and prices for {price} one time. "
        f"First draft in {opt.turnaround_days} days, no contract. Happy to change anything first.\n\n"
        f"Thanks,\n{opt.sender_name}\n{opt.sender_phone}\n{opt.mailing_address}\n\n"
        f'If you do not want emails from me, reply "no thanks" and I will not contact you again.\n'
    )

    return {
        "chat": chat,
        "sms": sms,
        "email_subject": subject,
        "email_body": body,
        "review_used": {"name": rv["name"], "source": rv["source"], "quote": rv["quote"]},
    }


def pitch_markdown(data: dict, pitch: dict, opener_by_grok: bool = False) -> str:
    rv = pitch["review_used"]
    return (
        f"# Pitch: {data['business_name']}\n\n"
        "DRAFT ONLY. Review before sending. Replace the bracketed placeholders. "
        "Send commercial email only with a real mailing address and honor opt-outs.\n\n"
        f"## Chat message\n{pitch['chat']}\n\n"
        f"## Text (SMS)\n{pitch['sms']}\n\n"
        f"## Email\n**Subject:** {pitch['email_subject']}\n\n{pitch['email_body']}\n"
        f"---\nReview quoted: {rv['name']} / {rv['source']}.\n"
        + ("Opening sentence drafted by Grok and checked by Reviewsmith's guardrails. Read it before sending.\n" if opener_by_grok else "")
    )
