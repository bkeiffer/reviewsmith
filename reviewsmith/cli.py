"""Command line interface: python -m reviewsmith <validate|build|build-all> ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .pitch import PitchOptions, build_pitch, pitch_markdown
from .polish import polish_copy
from .render import render_site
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


def build_one(path: Path, out_root: Path, args) -> dict:
    data = load_business(path)
    if args.no_polish:
        from .render import default_copy

        copy, mode = default_copy(data), "template"
    else:
        copy, mode = polish_copy(data)
    maker = args.sender_name or "Reviewsmith"
    html_doc = render_site(data, copy=copy, base_dir=path.parent, maker=maker, min_rating=args.min_rating)
    pitch = build_pitch(data, _pitch_opts(args))

    out = out_root / data["slug"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html_doc, encoding="utf-8")
    (out / "pitch.md").write_text(pitch_markdown(data, pitch), encoding="utf-8")
    return {"slug": data["slug"], "business": data["business_name"], "copy_mode": mode,
            "html": str(out / "index.html"), "pitch": str(out / "pitch.md")}


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--out", default="out", help="output folder (default: out)")
    p.add_argument("--no-polish", action="store_true", help="never call the Grok API, even if XAI_API_KEY is set")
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
            r = build_one(args.file, Path(args.out), args)
            print(json.dumps(r, indent=2))
            return 0
        files = sorted(args.folder.glob("*.json"))
        if not files:
            print(f"no .json files in {args.folder}", file=sys.stderr)
            return 1
        results = [build_one(f, Path(args.out), args) for f in files]
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / "manifest.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        for r in results:
            print(f"built {r['slug']:<36} copy={r['copy_mode']}")
        return 0
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
