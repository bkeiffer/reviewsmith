# Reviewsmith

**Give it a local business's public facts. Get back a branded one-page website mockup and a short, honest pitch.**

Small service businesses (pool cleaners, roofers, HVAC, landscapers) often have great reviews and no real website. Reviewsmith turns what is already public (name, services, brand colours, logo and the customer reviews people wrote) into a preview you can show them in minutes, so the conversation starts with "here's what your site could look like" instead of a cold pitch.

- **Zero dependencies.** Pure Python 3.9+ standard library. No paid service required.
- **Deterministic by default.** The same input always gives the same page.
- **Optional Grok polish.** Set `XAI_API_KEY` and the xAI API rewrites only the tagline and one hero sentence. Without a key it falls back to template copy.
- **Reviews are never rewritten.** Quotes are rendered verbatim, attributed by first name + last initial with a link to the source.

![Reviewsmith demo, fictional Cedar Loop Pool Care example](docs/demo.gif)

_A 42-second walkthrough of a **fictional** example: the business.json, the CLI build, then the desktop and mobile preview. [MP4 version](docs/demo.mp4) (H.264)._


![Cedar Loop Pool Care mockup, desktop (fictional example)](docs/screenshots/cedar-loop-pool-care-desktop.png)

<p>
<img src="docs/screenshots/northstar-heating-cooling-mobile.png" alt="Northstar Heating & Cooling mockup, mobile (fictional example)" width="220">
<img src="docs/screenshots/brightpath-landscaping-mobile.png" alt="Brightpath Landscaping mockup, mobile (fictional example)" width="220">
</p>

_These screenshots are generated from the three **fictional** example inputs in [`examples/`](examples/). The companies, reviews, ratings, addresses and `555-01xx` phone numbers were invented for the demo. They are not real businesses._

A hosted copy of the three fictional previews lives at [bkeiffer.github.io/reviewsmith](https://bkeiffer.github.io/reviewsmith/).

Sibling project: [FeedGuard](https://github.com/bkeiffer/feedguard) checks a Shopify store's public product data against Google's product data spec.

## Quickstart

```bash
git clone <this repo> && cd reviewsmith

# 1. check an input file against the schema
python -m reviewsmith validate examples/*.json

# 2. build one business
python -m reviewsmith build examples/cedar-loop-pool-care.json --out out

# 3. or build a whole folder
python -m reviewsmith build-all examples --out out \
  --sender-name "Your Name" --sender-phone "(555) 010-0100" \
  --mailing-address "100 Example Yard, Millford Crossing" \
  --preview-link "https://your-host.example/previews/cedar-loop-pool-care/"

# 4. open out/cedar-loop-pool-care/index.html in a browser, read out/cedar-loop-pool-care/pitch.md
```

Each business produces:

| File | What it is |
|---|---|
| `out/<slug>/index.html` | One self-contained page (inline CSS, logo embedded). Host it anywhere static. |
| `out/<slug>/pitch.md` | Draft chat message, SMS and email. Placeholders stay in brackets until you pass the flags above. |
| `out/manifest.json` | (build-all) which copy mode each page used. |

Screenshots (needs Chrome or Chromium; Pillow is optional for trimming):

```bash
scripts/screenshots.sh            # reads out/, writes docs/screenshots/
CHROME=/path/to/chromium scripts/screenshots.sh
```

Tests:

```bash
python -m unittest discover -s tests -t . -v
```

## Input format

One JSON file per business, validated by [`schema/business.schema.json`](schema/business.schema.json) (JSON Schema, draft 2020-12). Required: `slug`, `business_name`, `trade`, `city`, `phone`, `service_area`, `services`, `reviews`, `sources`. Example:

```json
{
  "slug": "cedar-loop-pool-care",
  "business_name": "Cedar Loop Pool Care",
  "trade": "pool service",
  "city": "Millford Crossing",
  "phone": "(555) 010-0142",
  "service_area": "Millford Crossing and nearby creek-side neighborhoods",
  "brand": { "logo": null, "colors": { "primary": "#0b5d8a", "accent": "#f2a900" } },
  "rating": { "value": 4.8, "count": 27, "source": "Sample listing", "url": "https://example.com/listings/cedar-loop-pool-care" },
  "reviews": [
    { "quote": "They come every Tuesday without fail, and the water has stayed clear all summer.", "name": "Maya K.", "source": "Sample review", "url": "https://example.com/listings/cedar-loop-pool-care" }
  ],
  "services": ["Weekly pool cleaning", "Chemical balancing"],
  "sources": ["https://example.com/listings/cedar-loop-pool-care"]
}
```

The checked-in examples are fictional. For a real business, copy a quote exactly as it appears on a public page, attribute it by first name + last initial, and link the source.

The schema rejects empty review lists, full-name attribution, unknown fields, bad colours and bad phone numbers.

## Optional: Grok API copy polish

```bash
export XAI_API_KEY=...            # from console.x.ai (API calls are billed per token)
export XAI_MODEL=grok-4.7         # optional, default grok-4.7
python -m reviewsmith build-all examples --out out
python -m reviewsmith build-all examples --out out --no-polish   # force template copy
```

What is sent: the business name, trade, city and service area. What is **not** sent: reviews, phone numbers, emails. The reply must be valid JSON within length limits, or the build silently uses the template copy. One business costs a few hundred tokens. If a business already has its own public tagline, that tagline is kept.

## Responsible use (please read)

- **Public facts only.** Never invent a review, rating, award, licence, year in business or price.
- **Previews, not endorsements.** Every page carries a "preview, not a live site" ribbon. Do not publish a mockup as the business's real site without their approval.
- **Reviews.** Quote a few short reviews with attribution and a link to the source. Do not scrape platforms against their terms or republish reviews at scale. Some platforms restrict reuse of review content, so get the owner's OK before a mockup goes live.
- **Star badge.** The rating badge is only shown at or above `--min-rating` (default 4.0). The generator doesn't hide anything else or alter ratings. Quote the real number.
- **Outreach rules.** The email pitch includes a mailing-address slot and an opt-out line (CAN-SPAM). Don't text or call anyone who hasn't agreed, follow the rules of the platform you message on, and stop when asked.
- If you are a listed business and want your example removed, open an issue.

## How it works

```
business.json ──validate──▶ render.py ──▶ out/<slug>/index.html
                   │            ▲
                   │       polish.py (optional Grok API, falls back to template)
                   └──────▶ pitch.py ──▶ out/<slug>/pitch.md
```

- `reviewsmith/schema.py`: small JSON Schema validator for the subset the schema uses (cross-checked against `jsonschema` in tests when installed).
- `reviewsmith/render.py`: palette derivation (readable text on any brand colour), logo embedding, HTML escaping.
- `reviewsmith/pitch.py`: picks the shortest strong review already in your file, never writes new ones.
- `reviewsmith/polish.py`: opt-in Grok step with strict validation and a safe fallback.

## Built with Grok

Reviewsmith's first version was written and tested by **Grok Bot** working from a human-written plan, and the project is meant to grow with Grok Build and the Grok API:

- **Grok Bot** wrote the schema, generator, tests and screenshots, and researched the public example data.
- **Grok API (optional):** the polish step above calls `https://api.x.ai/v1/chat/completions`. It is off unless you set `XAI_API_KEY`.
- **Next:** a Grok-powered chat widget for the generated sites and a review-source importer.

Human review is required for every pitch before anything is sent.

## Status and roadmap

Early (v0.1). Done: schema, generator, pitch drafts, optional polish, tests, screenshots. Planned: more trade templates, per-business logo/colour extraction helper, one-click static hosting recipe, chat-widget add-on.

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Reviewsmith contributors.
