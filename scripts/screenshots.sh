#!/usr/bin/env bash
# Render desktop + mobile screenshots of every built mockup using headless Chrome/Chromium.
# Usage: scripts/screenshots.sh [out_dir] [screenshots_dir]
set -euo pipefail
OUT="${1:-out}"
SHOTS="${2:-docs/screenshots}"
CHROME="${CHROME:-$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)}"
[ -n "$CHROME" ] || { echo "Install Chrome or Chromium, or set CHROME=/path/to/browser" >&2; exit 1; }
mkdir -p "$SHOTS"
for dir in "$OUT"/*/; do
  slug="$(basename "$dir")"
  [ -f "$dir/index.html" ] || continue
  url="file://$(cd "$dir" && pwd)/index.html"
  "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --window-size=1280,2800 --screenshot="$SHOTS/$slug-desktop.png" "$url" >/dev/null 2>&1
  "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --window-size=390,3600 --screenshot="$SHOTS/$slug-mobile.png" "$url" >/dev/null 2>&1
  echo "shot $slug"
done
python3 "$(dirname "$0")/trim_whitespace.py" "$SHOTS" || true
