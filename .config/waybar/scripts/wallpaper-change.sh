#!/usr/bin/env bash
set -eu

WALLDIR="$HOME/Pictures/wallpapers"
WP="$(find "$WALLDIR" -type f ! -name '.*' \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) | shuf -n 1)"
[ -n "$WP" ] || exit 1

awww img "$WP" --transition-type random --transition-duration 2.5 || exit 1

python3 - "$WP" "$WALLDIR" <<'PY'
import os, re, sys, tempfile
from pathlib import Path

wp, walldir = Path(sys.argv[1]), Path(sys.argv[2])
rel = wp.relative_to(walldir)
lock = (Path.home() / ".config/hypr/hyprlock.conf").resolve()
if lock.exists():
    content = lock.read_text()
    def replace_bg(match):
        return re.sub(
            r"(?m)^([ \t]*path[ \t]*=[ \t]*).*$",
            lambda m: f"{m[1]}~/Pictures/wallpapers/{rel}",
            match[0],
        )
    updated = re.sub(r"(?ms)^[ \t]*background[ \t]*\{.*?^\}", replace_bg, content, count=1)
    if updated != content:
        with tempfile.NamedTemporaryFile(mode="w", dir=lock.parent, delete=False) as out:
            tmp = Path(out.name)
            try:
                out.write(updated)
                out.flush()
                tmp.chmod(lock.stat().st_mode)
                os.replace(tmp, lock)
            finally:
                tmp.unlink(missing_ok=True)
PY

python3 "$HOME/.config/hypr/scripts/wallpaper-theme.py" --wait
