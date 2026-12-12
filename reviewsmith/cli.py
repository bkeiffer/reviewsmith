"""Command line interface: python -m reviewsmith <validate|build|build-all> ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, assist, grok, polish
from .pitch import PitchOptions, build_pitch, pitch_markdown
from .render import default_copy, render_site
from .schema import load_business


def _pitch_opts(args) -> PitchOptions:
    opt = PitchOptions(price=args.price, min_rating=args.min_rating)
    if args.sender_name:
        opt.sender_name = args.sender_name
    if args.sender_phone:
        opt.sender_phone = args.sender_phone
    if args.mailing_address:
        opt.mailing_address = args.mailing_address
    if args.preview_link:
        opt.preview_link = args.preview_link
    return opt


def grok_step(data: dict, args, ledger: grok.Ledger) -> tuple[dict, dict | None, str, str]:
    """Run the Grok steps. Returns (copy, assist, copy_mode, pitch_mode).

    copy_mode is 'grok', 'grok-sample' (replayed saved output) or 'template'.
    pitch_mode is the same, or 'off' when --grok-pitch was not asked for and nothing was replayed.
    """
    template = default_copy(data)
    if args.no_polish:
        return template, None, "template", "off"

    # Demo mode: replay saved real outputs. No key, no network. Samples go through the same validators.
    if args.replay_grok:
        doc = grok.Samples(args.replay_grok).load(data)
        if not doc:
            print(f"note: no matching saved sample for {data['slug']}; using template copy", file=sys.stderr)
            return template, None, "template", "off"
        calls = doc.get("calls", {})
        copy_ok = polish.validate(data, calls.get(polish.CALL, {}).get("reply", {})) if polish.CALL in calls else None
        assist_ok = assist.validate(data, calls.get(assist.CALL, {}).get("reply", {})) if assist.CALL in calls else None
        ledger.replayed_calls += len(calls)
        model = doc.get("model")
        copy = {**(copy_ok or template), "grok_model": model, "grok_sample": True} if copy_ok else template
        if assist_ok and assist_ok["themes"]:
            copy = {**copy, "themes": assist_ok["themes"], "grok_model": model, "grok_sample": True}
        return copy, assist_ok, "grok-sample" if copy_ok else "template", "grok-sample" if assist_ok else "off"

    if not polish.enabled():
        return template, None, "template", "off"

    recorded: dict = {}
    copy, copy_mode = template, "template"
    got = polish.generate(data)
    if got:
        ledger.add_live(got[1])
        recorded[polish.CALL] = {"reply": got[0], "usage": got[1]}
        ok = polish.validate(data, got[0])
        if ok:
            copy, copy_mode = {**ok, "grok_model": got[1].get("model")}, "grok"

    assist_ok, pitch_mode = None, "off"
    if args.grok_pitch:
        got = assist.generate(data)
        pitch_mode = "template"
        if got:
            ledger.add_live(got[1])
            recorded[assist.CALL] = {"reply": got[0], "usage": got[1]}
            assist_ok = assist.validate(data, got[0])
            if assist_ok:
                pitch_mode = "grok"
                if assist_ok["themes"]:
                    copy = {**copy, "themes": assist_ok["themes"], "grok_model": got[1].get("model")}
    if args.save_grok and recorded:
        grok.Samples(args.save_grok).save(data, recorded)
    return copy, assist_ok, copy_mode, pitch_mode


def build_one(path: Path, out_root: Path, args, ledger: grok.Ledger | None = None) -> dict:
    data = load_business(path)
    ledger = ledger or grok.Ledger()
    copy, assisted, mode, pitch_mode = grok_step(data, args, ledger)
    maker = args.sender_name or "Reviewsmith"
    html_doc = render_site(data, copy=copy, base_dir=path.parent, maker=maker, min_rating=args.min_rating)
    opener = assisted["opener"] if assisted else None
    pitch = build_pitch(data, _pitch_opts(args), opener=opener)

    out = out_root / data["slug"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html_doc, encoding="utf-8")
    (out / "pitch.md").write_text(pitch_markdown(data, pitch, opener_by_grok=bool(opener)), encoding="utf-8")
    return {"slug": data["slug"], "business": data["business_name"], "copy_mode": mode, "pitch_mode": pitch_mode,
            "html": str(out / "index.html"), "pitch": str(out / "pitch.md")}


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--out", default="out", help="output folder (default: out)")
    p.add_argument("--no-polish", action="store_true", help="never use Grok, even if XAI_API_KEY is set")
    p.add_argument("--grok-pitch", action="store_true",
                   help="also ask Grok to read the reviews and draft a pitch opener plus review themes (sends review text)")
    p.add_argument("--save-grok", type=Path, metavar="DIR", help="save live Grok replies and token usage as sample files in DIR")
    p.add_argument("--replay-grok", type=Path, metavar="DIR",
                   help="demo mode: use saved sample files from DIR instead of calling the API (no key needed)")
    p.add_argument("--sender-name", help="your name, used in the preview ribbon and pitch")
    p.add_argument("--sender-phone", help="your phone for the pitch")
    p.add_argument("--mailing-address", help="physical mailing address for commercial email (CAN-SPAM)")
    p.add_argument("--preview-link", help="URL where you host the preview")
    p.add_argument("--price", type=int, default=399, help="price quoted in the pitch (default 399)")
    p.add_argument("--min-rating", type=float, default=4.0,
                   help="only show the star badge and quote the rating at or above this value (default 4.0)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="reviewsmith", description=__doc__)
    ap.add_argument("--version", action="version", version=f"reviewsmith {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate", help="check business.json files against the schema")
    v.add_argument("files", nargs="+", type=Path)

    b = sub.add_parser("build", help="build one business.json into a site mockup and pitch")
    b.add_argument("file", type=Path)
    _add_common(b)

    ba = sub.add_parser("build-all", help="build every *.json in a folder")
    ba.add_argument("folder", type=Path)
    _add_common(ba)

    args = ap.parse_args(argv)

    try:
        if args.cmd == "validate":
            for f in args.files:
                load_business(f)
                print(f"ok  {f}")
            return 0
        if args.cmd == "build":
            ledger = grok.Ledger()
            r = build_one(args.file, Path(args.out), args, ledger)
            print(json.dumps(r, indent=2))
            if ledger.summary():
                print(ledger.summary())
            return 0
        files = sorted(args.folder.glob("*.json"))
        if not files:
            print(f"no .json files in {args.folder}", file=sys.stderr)
            return 1
        ledger = grok.Ledger()
        results = [build_one(f, Path(args.out), args, ledger) for f in files]
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / "manifest.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        for r in results:
            print(f"built {r['slug']:<36} copy={r['copy_mode']:<12} pitch={r['pitch_mode']}")
        if ledger.summary():
            print(ledger.summary())
        return 0
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
