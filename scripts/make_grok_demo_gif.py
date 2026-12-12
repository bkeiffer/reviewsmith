"""Render docs/grok-demo.gif: a short walkthrough of the Grok steps (needs Pillow).

Nothing here is invented. The terminal text comes from
  * examples/grok-samples/*.json  (real xAI API replies and token usage saved by --save-grok),
  * a real run of the offline replay command (executed when this script runs), and
  * the real screenshot docs/screenshots/cedar-loop-pool-care-desktop.png.
The first scene re-prints what the live run printed, rebuilt from the usage saved in the sample files.
All businesses are fictional.

Usage: python3 scripts/make_grok_demo_gif.py
"""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reviewsmith import assist  # noqa: E402

W, H = 960, 540
BG, FG, DIM, GREEN, AMBER, BLUE = (16, 24, 36), (225, 232, 240), (130, 147, 166), (120, 220, 150), (245, 190, 70), (110, 180, 255)
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
BOLD = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 15)
LH = 21
frames, durations = [], []


def canvas(title):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 30], fill=(28, 40, 58))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([12 + i * 20, 9, 24 + i * 20, 21], fill=c)
    d.text((90, 7), title, font=FONT, fill=DIM)
    return im, d


def push(im, ms):
    frames.append(im.copy())
    durations.append(ms)


def draw_lines(d, lines, top=44):
    y = top
    for text, color in lines:
        for chunk in textwrap.wrap(text, 104, subsequent_indent="  ") or [""]:
            d.text((16, y), chunk, font=FONT, fill=color)
            y += LH
    return y


def scene(title, cmd, out_lines, banner=None, hold=1800):
    shown = []
    typed = 0
    step = 4
    while cmd and typed < len(cmd):
        typed = min(len(cmd), typed + step)
        im, d = canvas(title)
        draw_lines(d, shown + [("$ " + cmd[:typed] + "_", FG)])
        push(im, 45)
    if cmd:
        shown.append(("$ " + cmd, FG))
        push(_with(title, shown)[0], 250)
    for line in out_lines:
        shown.append(line)
        im, d = canvas(title)
        draw_lines(d, shown)
        if banner:
            d.rectangle([0, H - 34, W, H], fill=(40, 52, 30))
            d.text((16, H - 27), banner, font=BOLD, fill=AMBER)
        push(im, 260)
    frames[-1], durations[-1] = frames[-1], hold


def _with(title, lines):
    im, d = canvas(title)
    draw_lines(d, lines)
    return im, d


# --- real data ---
samples = {p.stem: json.loads(p.read_text()) for p in sorted((ROOT / "examples" / "grok-samples").glob("*.json"))}
inputs = {s: json.loads((ROOT / "examples" / f"{s}.json").read_text()) for s in samples}
calls = [c["usage"] for d in samples.values() for c in d["calls"].values()]
ptok = sum(u["prompt_tokens"] for u in calls)
ctok = sum(u["completion_tokens"] for u in calls)
cost = sum(u.get("cost_usd", 0) for u in calls)
model = next(iter(samples.values()))["model"]

live = [(f"built {s:<36} copy=grok         pitch=grok", GREEN) for s in samples]
live.append((f"grok usage: {len(calls)} API call(s), {ptok} prompt + {ctok} completion tokens, ${cost:.4f} "
             f"(cost as reported by the API; model {model})", AMBER))
scene("1. live run: your own XAI_API_KEY, fictional examples",
      "python3 -m reviewsmith build-all examples --out out --grok-pitch --save-grok examples/grok-samples", live)

cedar = samples["cedar-loop-pool-care"]["calls"]["pitch_assist"]["reply"]
kept = assist.validate(inputs["cedar-loop-pool-care"], cedar)
lines = [("# examples/grok-samples/cedar-loop-pool-care.json  (what Grok sent back)", DIM),
         ("opener: " + cedar["opener"], BLUE)]
lines += [(f"theme:  {t['label']}  (review #{t['review_index']})", BLUE) for t in cedar["themes"]]
lines += [("", FG), (f"guardrails: opener passed, themes kept {len(kept['themes'])} of {len(cedar['themes'])}"
                     " (each kept theme shares a word with the review it cites)", GREEN)]
scene("2. every reply is checked in plain Python before use", None, lines,
      banner="SAMPLE OUTPUT from a real Grok call. Fictional business.")

env = {k: v for k, v in os.environ.items() if k != "XAI_API_KEY"}
res = subprocess.run([sys.executable, "-m", "reviewsmith", "build-all", "examples", "--out", "/tmp/demo-out",
                      "--replay-grok", "examples/grok-samples"], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
replay = [(ln, GREEN if ln.startswith("built") else AMBER) for ln in res.stdout.splitlines()]
scene("3. demo mode: no key, no network, no cost",
      "python3 -m reviewsmith build-all examples --out out --replay-grok examples/grok-samples", replay,
      banner="Replays the saved sample output through the same validators.")

shot = Image.open(ROOT / "docs" / "screenshots" / "cedar-loop-pool-care-desktop.png").convert("RGB")
top = int(shot.height * 0.36)
crop = shot.crop((0, top, shot.width, min(shot.height, top + 800)))
crop = crop.resize((int(crop.width * (H - 62) / crop.height), H - 62))
im, d = canvas("4. the generated page (fictional example, Grok-drafted copy and themes)")
im.paste(crop, ((W - crop.width) // 2, 36))
d.rectangle([0, H - 24, W, H], fill=(40, 52, 30))
d.text((16, H - 21), "Reviews are verbatim. Grok only drafts the hero sentence, pitch opener and theme chips.", font=FONT, fill=AMBER)
push(im, 4500)

pal = [f.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
out = ROOT / "docs" / "grok-demo.gif"
pal[0].save(out, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True)
print(f"wrote {out} ({out.stat().st_size // 1024} KB, {len(frames)} frames)")
