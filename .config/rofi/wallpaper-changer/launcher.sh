#!/usr/bin/env python3
"""Select a wallpaper by index, preserving its full path."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

def main():
    home = Path.home()
    folder = home / "Pictures/wallpapers"
    images = sorted(p for p in folder.rglob("*")
                    if p.is_file() and not p.name.startswith(".")
                    and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
                    and "\n" not in str(p) and "\r" not in str(p))
    if not images:
        return
    rows = "".join(f"{p.relative_to(folder)}\0icon\x1f{p}\n" for p in images)
    selected = subprocess.run(
        ["rofi", "-dmenu", "-p", "Wallpaper", "-show-icons", "-format", "i",
         "-theme", str(home / ".config/rofi/wallpaper-changer/theme.rasi")],
        input=rows, text=True, capture_output=True)
    index = selected.stdout.strip()
    if selected.returncode or not index.isdecimal() or int(index) >= len(images):
        return
    wallpaper = images[int(index)]
    subprocess.run(["awww", "img", str(wallpaper), "--transition-type", "random",
                    "--transition-duration", "2.5"], check=True)
    lock = (home / ".config/hypr/hyprlock.conf").resolve()
    content = lock.read_text()
    rel_wp = f"~/Pictures/wallpapers/{wallpaper.relative_to(folder)}"
    def background(match):
        return re.sub(r"(?m)^([ \t]*path[ \t]*=[ \t]*).*$",
                      lambda line: line[1] + rel_wp, match[0])
    updated = re.sub(r"(?ms)^[ \t]*background[ \t]*\{.*?^\}", background, content)
    if updated != content:
        with tempfile.NamedTemporaryFile(mode="w", dir=lock.parent, delete=False) as output:
            temp = Path(output.name)
            try:
                output.write(updated)
                output.flush()
                temp.chmod(lock.stat().st_mode)
                os.replace(temp, lock)
            finally:
                temp.unlink(missing_ok=True)
    subprocess.run(["python3", str(home / ".config/hypr/scripts/wallpaper-theme.py"),
                    "--wait"], check=True)

if __name__ == "__main__":
    main()
