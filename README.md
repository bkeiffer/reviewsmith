# Reviewsmith

**Give it a local business's public facts. Get back a branded one-page website mockup and a short, honest pitch.**

Small service businesses (pool cleaners, roofers, HVAC, landscapers) often have great reviews and no real website. Reviewsmith turns what is already public (name, services, brand colours, logo and the customer reviews people wrote) into a preview you can show them in minutes, so the conversation starts with "here's what your site could look like" instead of a cold pitch.

- **Zero dependencies.** Pure Python 3.9+ standard library. No paid service required.
- **Deterministic by default.** The same input always gives the same page.
- **Grok where it helps.** With your own `XAI_API_KEY`, Grok drafts the hero copy, a personal pitch opener and review themes ([how Grok is used](#how-grok-is-used)). Without a key it falls back to template copy, and a no-key demo mode replays saved real output.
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
python3 -m unittest discover -s tests -t . -v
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

## How Grok is used

Reviewsmith calls the **xAI (Grok) API** at two points of the pipeline. Both are optional, both run only on the machine that holds your key, and both are checked by plain Python before anything reaches a page or a pitch.

![Grok steps, fictional example](docs/grok-demo.gif)

_The terminal scenes are built from the real saved replies and token counts in [`examples/grok-samples/`](examples/grok-samples/) plus a real offline replay run ([`scripts/make_grok_demo_gif.py`](scripts/make_grok_demo_gif.py) regenerates the GIF). The business is **fictional**._

| | |
|---|---|
| **Model** | `grok-4.20-0309-non-reasoning` by default (the cheapest current text model on xAI when this was written, so no hidden reasoning tokens). Override with `XAI_MODEL`. |
| **Endpoint** | The OpenAI-compatible `POST https://api.x.ai/v1/chat/completions` with schema-constrained JSON output (`response_format: json_schema`). Override with `XAI_BASE_URL`. |
| **Key handling** | Read from the `XAI_API_KEY` environment variable of whoever runs the CLI (bring your own key). It is never written to a file, a sample, or a log, and never sent to a browser. The GitHub Pages demo is static and cannot call the API. |
| **Cost** | See [Cost per run](#cost-per-run). |

### Step 1: site copy (`polish.py`, on whenever `XAI_API_KEY` is set)

Grok writes the hero sentence (and the tagline, unless the business already has its own). **Sent:** business name, trade, city, service area. **Not sent:** reviews, phone, email, address.
Prompt (abridged): _"Write copy for a small local business website. Business: {name} ({trade}) in {city}. Reply with JSON only… tagline: at most 80 characters, plain and specific, no hype, no claims about awards, years in business, licensing or prices. hero_sub: one sentence, at most 140 characters, mentioning the service area… Use only the facts above. Do not invent facts, and do not say who the customers are or how good the work is."_

### Step 2: pitch opener and review themes (`assist.py`, opt-in with `--grok-pitch`)

Grok reads the numbered review quotes already in your input file and returns (a) **one opener sentence** for the outreach message ("Customers appreciate how…") and (b) up to **three short theme labels**, each pointing at the review that supports it. The opener goes in front of the chat and email drafts; the labels show as chips above the reviews.
**Sent:** business name, trade, city, services, the review quotes in your file. Only use reviews you are allowed to use; the checked-in examples are fictional.

### Guardrails (all enforced in code, covered by tests)

- **Reviews are never rewritten.** Grok only ever sees them; the page prints every quote verbatim from your JSON file.
- **Replies must validate.** Wrong shape, too long, HTML, any digit, quotation marks, exclamation marks, or words like _best, award, licensed, insured, guarantee, years, only, free_ (and, for site copy, claims such as _professional, quality, residential, businesses_) make Reviewsmith drop the reply and use the template copy. A failed or offline call never breaks a build.
- **Themes must be grounded.** A theme label must share a word with the review it cites and cite a real, unused review number, or it is dropped. (In the saved run, Grok proposed three themes for the Cedar Loop example and the check kept two.)
- **Previews, not endorsements.** The "preview, not a live site" ribbon stays, and the page footer says the copy was drafted by Grok. Every pitch is a draft a human reads before sending. The pitch file says when its opener came from Grok.
- **Stale samples are ignored.** Saved samples carry a SHA-256 of the exact input file; edit the business and the sample stops applying.

### Try it with your own key

```bash
export XAI_API_KEY=...                       # console.x.ai, billed per token
python3 -m reviewsmith build-all examples --out out --grok-pitch
# prints: grok usage: 6 API call(s), 2780 prompt + 404 completion tokens, $0.0029 (cost as reported by the API; ...)
python3 -m reviewsmith build-all examples --out out --grok-pitch --save-grok my-samples   # keep the replies
```

### Demo mode: saved real output, no key

```bash
python3 -m reviewsmith build-all examples --out out --replay-grok examples/grok-samples
```

The files in [`examples/grok-samples/`](examples/grok-samples/) are real replies from one live run on 2026-12-11 for the three fictional examples, saved with their token usage. They are labeled **SAMPLE OUTPUT** in the file, in the CLI manifest (`grok-sample`), and in the page footer. The hosted demo pages at [bkeiffer.github.io/reviewsmith](https://bkeiffer.github.io/reviewsmith/) were built this way.

### Cost per run

Numbers are from the saved live run (3 fictional businesses, both steps, 6 API calls): **2,780 prompt + 404 completion tokens in total, $0.0029 as reported by the API** (its `cost_in_usd_ticks` field), so about **$0.001 per business**. Step 1 alone is roughly 370 prompt + 40 completion tokens per business; step 2 roughly 555 + 95. At list price ($1.25 per 1M input, $2.50 per 1M output tokens) that is well under a tenth of a cent per call; the API's own figure is a little lower when part of the prompt is cached. Prices change, so check [console.x.ai](https://console.x.ai).

### Why not a live demo on the web page?

A static page cannot hold a secret key, and a key in client-side code is a leaked key. So the live path is a CLI that uses the caller's own key, and the web demo replays saved output. If you later put this behind a serverless function, keep `XAI_API_KEY` in that function's secret store, rate-limit it, and keep the same validators in front of the model reply.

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
                   │       polish.py (Grok: hero copy, falls back to template)
                   └──────▶ pitch.py ──▶ out/<slug>/pitch.md
                                ▲
                          assist.py (Grok: opener + themes, opt-in)
```

- `reviewsmith/schema.py`: small JSON Schema validator for the subset the schema uses (cross-checked against `jsonschema` in tests when installed).
- `reviewsmith/render.py`: palette derivation (readable text on any brand colour), logo embedding, HTML escaping.
- `reviewsmith/pitch.py`: picks the shortest strong review already in your file, never writes new ones.
- `reviewsmith/polish.py`, `reviewsmith/assist.py`: the two Grok steps, each with a prompt builder, a validator and a safe fallback. `reviewsmith/grok.py`: shared client, usage ledger and saved-sample replay.

## Built with Grok

Reviewsmith's first version was written and tested by **Grok Bot** working from a human-written plan, and Grok is now part of what the tool does:

- **Grok Bot** wrote the schema, generator, tests and screenshots, and researched the public example data.
- **Grok API (v0.2):** hero copy, pitch openers and review themes, with guardrails, real token accounting and replayable sample output. See [How Grok is used](#how-grok-is-used).
- **Next:** a Grok-powered chat widget for the generated sites and a review-source importer.

Human review is required for every pitch before anything is sent.

## Status and roadmap

Early (v0.2). Done: schema, generator, pitch drafts, Grok copy/opener/themes with replayable samples, tests, screenshots. Planned: more trade templates, per-business logo/colour extraction helper, one-click static hosting recipe, chat-widget add-on.

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Reviewsmith contributors.
