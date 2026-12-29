#!/usr/bin/env python3
"""
Compact frosted-glass OSD pill anchored directly below the active Waybar module.
Fast-path socket client runs BEFORE GTK imports; flock prevents duplicate windows on rapid scroll/swipe.
"""

import fcntl
import json
import os
import socket
import sys
import time
from pathlib import Path

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
SOCK_PATH = RUNTIME_DIR / "waybar-osd.sock"
LOCK_PATH = RUNTIME_DIR / "waybar-osd.lock"


def try_send_existing(payload: dict) -> bool:
    if not SOCK_PATH.exists():
        return False
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(0.12)
    try:
        s.connect(str(SOCK_PATH))
        s.sendall((json.dumps(payload) + "\n").encode())
        return True
    except Exception:
        return False
    finally:
        s.close()


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(2)
    payload = {
        "module": sys.argv[1],
        "title": sys.argv[2],
        "pct": int(float(sys.argv[3])),
        "ms": int(sys.argv[4]) if len(sys.argv) > 4 else 1400,
    }

    # Fast path (~12ms): update existing pill without importing GTK/Cairo
    if try_send_existing(payload):
        return

    # Single-instance startup lock: if another instance is starting up, wait for its socket instead of spawning a second window
    lock_fd = open(LOCK_PATH, "a+")
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        for _ in range(30):
            time.sleep(0.02)
            if try_send_existing(payload):
                return
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if try_send_existing(payload):
            return

    os.environ.pop("GTK3_MODULES", None)
    import re
    import cairo
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GLib, Gtk, GtkLayerShell  # noqa: E402

    SCRIPT_DIR = Path(__file__).resolve().parent
    sys.path.insert(0, str(SCRIPT_DIR))
    import popup_pos  # noqa: E402

    WAYBAR_COLORS = Path.home() / ".config/waybar/colors.css"
    SWAYNC_COLORS = Path.home() / ".config/swaync/colors.css"
    PILL_W = 200
    PILL_H = 48
    BAR_BOTTOM_Y = 48

    def _parse_color(expr: str, fallback: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        expr = expr.strip()
        m = re.match(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)", expr)
        if m:
            r, g, b = float(m.group(1)) / 255.0, float(m.group(2)) / 255.0, float(m.group(3)) / 255.0
            a = float(m.group(4)) if m.group(4) is not None else 1.0
            return (r, g, b, a)
        m = re.match(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$", expr)
        if m:
            h = m.group(1)
            a = int(m.group(2), 16) / 255.0 if m.group(2) else 1.0
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, a)
        return fallback

    def load_theme_colors() -> dict[str, tuple[float, float, float, float]]:
        defs: dict[str, str] = {}
        for path in (SWAYNC_COLORS, WAYBAR_COLORS):
            if not path.exists():
                continue
            for line in path.read_text().splitlines():
                m = re.match(r"^@define-color\s+([\w-]+)\s+(.+?);\s*$", line)
                if m:
                    defs[m.group(1)] = m.group(2)

        bg = _parse_color(defs.get("glass-bg", ""), (0.055, 0.063, 0.082, 0.28))
        bg = (bg[0], bg[1], bg[2], max(0.28, min(0.75, bg[3])))
        fg = _parse_color(defs.get("fg", ""), (0.925, 0.937, 0.957, 1.0))
        border = _parse_color(defs.get("glass-border-side", ""), (1.0, 1.0, 1.0, 0.22))
        accent_hex = defs.get("accent", "")
        if not accent_hex:
            try:
                st = json.loads((Path.home() / ".config/hypr-theme-manager/state.json").read_text())
                accent_hex = (st.get("active_profile") or {}).get("global_style", {}).get("accent_color", "")
            except Exception:
                accent_hex = ""
        accent = _parse_color(accent_hex, (0.37, 0.92, 0.83, 1.0))
        trough = (fg[0], fg[1], fg[2], 0.18)
        return {"bg": bg, "fg": fg, "border": border, "accent": accent, "trough": trough}

    def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
        ctx.new_sub_path()
        ctx.arc(x + w - r, y + r, r, -1.5707963, 0)
        ctx.arc(x + w - r, y + h - r, r, 0, 1.5707963)
        ctx.arc(x + r, y + h - r, r, 1.5707963, 3.1415926)
        ctx.arc(x + r, y + r, r, 3.1415926, 4.7123890)
        ctx.close_path()

    class OsdPill(Gtk.Window):
        def __init__(self, initial: dict) -> None:
            super().__init__(type=Gtk.WindowType.TOPLEVEL)
            self.set_decorated(False)
            self.set_app_paintable(True)
            self.set_accept_focus(False)
            self.set_focus_on_map(False)
            self.set_size_request(PILL_W, PILL_H)

            visual = self.get_screen().get_rgba_visual()
            if visual is not None:
                self.set_visual(visual)

            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "osd-pill")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)

            self.colors = load_theme_colors()
            self.state = initial
            self.pos_cache: dict[str, int] = {}
            self.timer_id: int | None = None

            self.area = Gtk.DrawingArea()
            self.area.set_size_request(PILL_W, PILL_H)
            self.area.connect("draw", self.on_draw)
            self.add(self.area)

            self._apply_position(initial.get("module", "pulseaudio"))
            self._reset_timer(int(initial.get("ms", 1400)))
            self._setup_socket()
            self.show_all()

        def _apply_position(self, module_name: str) -> None:
            if module_name not in self.pos_cache:
                x_off, _ = popup_pos.compute_dropdown_pos(PILL_W, module_name=module_name, y_gap=6)
                self.pos_cache[module_name] = x_off
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, self.pos_cache[module_name])
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, BAR_BOTTOM_Y)

        def _reset_timer(self, ms: int) -> None:
            if self.timer_id is not None:
                GLib.source_remove(self.timer_id)
            self.timer_id = GLib.timeout_add(max(400, ms), self._on_timeout)

        def _on_timeout(self) -> bool:
            self.timer_id = None
            SOCK_PATH.unlink(missing_ok=True)
            Gtk.main_quit()
            return False

        def _setup_socket(self) -> None:
            SOCK_PATH.unlink(missing_ok=True)
            self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.srv.bind(str(SOCK_PATH))
            os.chmod(SOCK_PATH, 0o600)
            self.srv.listen(32)
            self.srv.setblocking(False)
            GLib.io_add_watch(self.srv.fileno(), GLib.IO_IN, self._on_socket)

        def _on_socket(self, _fd: int, _cond: GLib.IOCondition) -> bool:
            while True:
                try:
                    conn, _ = self.srv.accept()
                except BlockingIOError:
                    break
                try:
                    data = conn.recv(4096).decode(errors="replace").strip()
                finally:
                    conn.close()
                if data:
                    p = json.loads(data.splitlines()[-1])
                    if p.get("module") != self.state.get("module"):
                        self._apply_position(p.get("module", "pulseaudio"))
                    self.state = p
                    self._reset_timer(int(p.get("ms", 1400)))
                    self.area.queue_draw()
            return True

        def on_draw(self, _widget: Gtk.Widget, ctx: cairo.Context) -> bool:
            ctx.set_operator(cairo.OPERATOR_SOURCE)
            ctx.set_source_rgba(0, 0, 0, 0)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)

            c = self.colors
            rounded_rect(ctx, 1, 1, PILL_W - 2, PILL_H - 2, 14)
            ctx.set_source_rgba(*c["bg"])
            ctx.fill_preserve()
            ctx.set_line_width(1.2)
            ctx.set_source_rgba(*c["border"])
            ctx.stroke()

            title = str(self.state.get("title", ""))
            pct = max(0, min(100, int(self.state.get("pct", 0))))
            ctx.select_font_face("JetBrainsMono Nerd Font", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(12.5)
            ctx.set_source_rgba(*c["fg"])
            ctx.move_to(14, 21)
            ctx.show_text(title)

            bar_x, bar_y, bar_w, bar_h = 14, 31, PILL_W - 28, 5
            rounded_rect(ctx, bar_x, bar_y, bar_w, bar_h, 2.5)
            ctx.set_source_rgba(*c["trough"])
            ctx.fill()

            if pct > 0:
                fill_w = max(5.0, bar_w * (pct / 100.0))
                rounded_rect(ctx, bar_x, bar_y, fill_w, bar_h, 2.5)
                ctx.set_source_rgba(*c["accent"])
                ctx.fill()

            return False

    OsdPill(payload)
    try:
        Gtk.main()
    finally:
        SOCK_PATH.unlink(missing_ok=True)
        lock_fd.close()


if __name__ == "__main__":
    main()
