"""Simulated GTK4 preview widgets illustrating pending per-application themes."""

from __future__ import annotations

import os
import re
import subprocess

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk

from .generators import hex_to_rgb, rgba_css
from .models import IRIDESCENT_PALETTES, PRESET_META, ThemeProfile, ThemeStyleSettings, clamp


def _detect_wallpaper_path() -> str | None:
    try:
        out = subprocess.check_output(["awww", "query"], text=True, stderr=subprocess.DEVNULL, timeout=1.5)
        m = re.search(r"currently displaying:\s*image:\s*(.+)", out)
        if m and os.path.isfile(m.group(1).strip()):
            return m.group(1).strip()
    except Exception:
        pass
    return None


def _preview_css_for_class(cls: str, style: ThemeStyleSettings | None, fallback: ThemeStyleSettings) -> str:
    s = style or fallback
    r, g, b = hex_to_rgb(s.tint_color)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    fg = "#12151c" if (s.background_opacity >= 0.45 and lum > 150) else "#eef2f7"
    fg_muted = "#4c5566" if fg == "#12151c" else "#a2acbc"
    bg = rgba_css(s.tint_color, s.background_opacity)

    bo = s.border_opacity
    if s.preset == "iridescent_glass":
        c1, c2, c3 = IRIDESCENT_PALETTES[s.iridescent_palette]
        b_top = rgba_css(c1, clamp(bo + 0.12, 0.12, 0.80))
        b_side = rgba_css(c2, clamp(bo, 0.08, 0.70))
        b_bot = rgba_css(c3, clamp(bo * 0.8, 0.06, 0.60))
        grad = (
            f"linear-gradient(130deg, {rgba_css(c1, 0.14)} 0%, "
            f"{rgba_css(c2, 0.06)} 50%, {rgba_css(c3, 0.12)} 100%)"
        )
    elif s.preset == "liquid_glass_gradient":
        b_top = rgba_css("#ffffff", clamp(bo + 0.06, 0.08, 0.60))
        b_side = rgba_css("#ffffff", clamp(bo * 0.5, 0.04, 0.35))
        b_bot = rgba_css("#ffffff", clamp(bo * 0.3, 0.03, 0.22))
        stops = s.gradient_stops[:3]
        alpha = clamp(s.background_opacity + 0.14, 0.20, 0.55)
        if len(stops) == 2:
            grad = f"linear-gradient({s.gradient_direction}, {rgba_css(stops[0], alpha)} 0%, {rgba_css(stops[1], alpha)} 100%)"
        else:
            grad = (
                f"linear-gradient({s.gradient_direction}, {rgba_css(stops[0], alpha)} 0%, "
                f"{rgba_css(stops[1], alpha * 0.85)} 50%, {rgba_css(stops[2], alpha)} 100%)"
            )
    elif s.preset == "flat_transparency":
        edge = rgba_css("#ffffff", clamp(bo * 0.75, 0.05, 0.45))
        b_top = b_side = b_bot = edge
        grad = "none"
    else:
        b_top = rgba_css("#ffffff", clamp(bo + 0.06, 0.08, 0.55))
        b_side = rgba_css("#ffffff", clamp(bo * 0.5, 0.04, 0.32))
        b_bot = rgba_css("#ffffff", clamp(bo * 0.28, 0.02, 0.20))
        grad = "none"

    shadow_css = (
        f"0 4px {max(4, int(s.shadow_strength * 14))}px {rgba_css('#000000', clamp(s.shadow_strength * 0.45, 0.0, 0.45))}"
        if s.shadow_strength > 0.05
        else "none"
    )
    rad = min(18, max(0, s.corner_radius))
    blur_badge = "no blur" if s.blur_strength <= 0.05 else ("1-pass Kawase" if s.lightweight_mode else "Acrylic edge")

    return (
        f".{cls} {{\n"
        f"  background-color: {bg};\n"
        f"  background-image: {grad};\n"
        f"  color: {fg};\n"
        f"  border: 1px solid {b_side};\n"
        f"  border-top-color: {b_top};\n"
        f"  border-bottom-color: {b_bot};\n"
        f"  border-radius: {rad}px;\n"
        f"  box-shadow: {shadow_css};\n"
        f"}}\n"
        f".{cls} .pv-muted {{ color: {fg_muted}; }}\n"
        f".{cls} .pv-accent {{ background-color: {rgba_css(s.accent_color, 0.28)}; border-radius: {max(4, rad - 5)}px; }}\n"
        f"/* {blur_badge} */\n"
    )


class PreviewPanel(Gtk.Box):
    """Right-hand live simulated preview panel showing representative desktop widgets."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_size_request(360, -1)
        self.add_css_class("htm-preview-pane")

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label="Simulated Live Preview", xalign=0)
        title.add_css_class("title-4")
        disclaimer = Gtk.Label(
            label="Simulated GTK4 approximation of pending settings. Live Hyprland Acrylic/Kawase diffusion & edge refraction render only after Apply Theme.",
            xalign=0,
            wrap=True,
        )
        disclaimer.add_css_class("dim-label")
        disclaimer.add_css_class("caption")
        header.append(title)
        header.append(disclaimer)
        self.append(header)

        # Wallpaper-backed overlay stage
        overlay = Gtk.Overlay()
        overlay.set_vexpand(True)
        overlay.set_overflow(Gtk.Overflow.HIDDEN)
        overlay.add_css_class("htm-preview-stage")

        wp_path = _detect_wallpaper_path()
        if wp_path:
            pic = Gtk.Picture.new_for_filename(wp_path)
            pic.set_content_fit(Gtk.ContentFit.COVER)
            pic.set_can_shrink(True)
            overlay.set_child(pic)
        else:
            fallback_bg = Gtk.Box()
            fallback_bg.add_css_class("htm-preview-fallback-bg")
            overlay.set_child(fallback_bg)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        stack_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        stack_box.set_margin_top(10)
        stack_box.set_margin_bottom(10)
        stack_box.set_margin_start(10)
        stack_box.set_margin_end(10)

        # 1. Waybar strip (3 floating sections)
        self.wb_label = Gtk.Label(label="Waybar", xalign=0)
        self.wb_label.add_css_class("pv-section-tag")
        stack_box.append(self.wb_label)

        wb_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        wb_left = self._pill_box("pv-waybar", ["󰮯", "1", "2", "3", " 8%"])
        wb_left.get_first_child()
        wb_center = self._pill_box("pv-waybar", [" Track"])
        wb_right = self._pill_box("pv-waybar", ["󰤢", "󰕾 64%", "16:54"])
        wb_spacer1 = Gtk.Box()
        wb_spacer1.set_hexpand(True)
        wb_spacer2 = Gtk.Box()
        wb_spacer2.set_hexpand(True)
        wb_row.append(wb_left)
        wb_row.append(wb_spacer1)
        wb_row.append(wb_center)
        wb_row.append(wb_spacer2)
        wb_row.append(wb_right)
        stack_box.append(wb_row)

        # 2. SwayNC Notification card
        self.sw_label = Gtk.Label(label="Notifications (SwayNC)", xalign=0)
        self.sw_label.add_css_class("pv-section-tag")
        stack_box.append(self.sw_label)

        sw_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sw_card.add_css_class("pv-swaync")
        sw_card.add_css_class("pv-card-pad")
        sw_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sw_title = Gtk.Label(label="Theme Preview", xalign=0)
        sw_title.add_css_class("pv-bold")
        sw_time = Gtk.Label(label="now", xalign=1)
        sw_time.set_hexpand(True)
        sw_time.add_css_class("pv-muted")
        sw_top.append(sw_title)
        sw_top.append(sw_time)
        sw_body = Gtk.Label(label="Crisp text over optical translucent surface.", xalign=0, wrap=True)
        sw_body.add_css_class("pv-muted")
        sw_card.append(sw_top)
        sw_card.append(sw_body)
        stack_box.append(sw_card)

        # 3. Launcher + Emoji side-by-side
        mid_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        mid_grid.set_homogeneous(True)

        # Rofi App Launcher
        rofi_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.rofi_label = Gtk.Label(label="Launcher (Rofi)", xalign=0)
        self.rofi_label.add_css_class("pv-section-tag")
        rofi_col.append(self.rofi_label)

        rofi_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rofi_box.add_css_class("pv-rofi")
        rofi_box.add_css_class("pv-card-pad")
        rofi_search = Gtk.Label(label="  Search apps...", xalign=0)
        rofi_search.add_css_class("pv-muted")
        rofi_item1 = Gtk.Label(label="  Kitty Terminal", xalign=0)
        rofi_item1.add_css_class("pv-accent")
        rofi_item2 = Gtk.Label(label="  Thunar Files", xalign=0)
        rofi_item3 = Gtk.Label(label="  Firefox", xalign=0)
        rofi_box.append(rofi_search)
        rofi_box.append(rofi_item1)
        rofi_box.append(rofi_item2)
        rofi_box.append(rofi_item3)
        rofi_col.append(rofi_box)
        mid_grid.append(rofi_col)

        # Emoji Picker
        emoji_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.emoji_label = Gtk.Label(label="Emoji Picker", xalign=0)
        self.emoji_label.add_css_class("pv-section-tag")
        emoji_col.append(self.emoji_label)

        emoji_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        emoji_box.add_css_class("pv-emoji")
        emoji_box.add_css_class("pv-card-pad")
        emoji_search = Gtk.Label(label="󰞅  Emoji...", xalign=0)
        emoji_search.add_css_class("pv-muted")
        emoji_grid = Gtk.Grid(column_spacing=6, row_spacing=4)
        for idx, em in enumerate(["✨", "🫧", "🪟", "⚡", "🌙", "🎨", "📁", "🐧"]):
            lbl = Gtk.Label(label=em)
            if idx == 1:
                lbl.add_css_class("pv-accent")
            emoji_grid.attach(lbl, idx % 4, idx // 4, 1, 1)
        emoji_box.append(emoji_search)
        emoji_box.append(emoji_grid)
        emoji_col.append(emoji_box)
        mid_grid.append(emoji_col)
        stack_box.append(mid_grid)

        # 4. Terminal (Kitty) + File Manager (Thunar)
        bot_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bot_grid.set_homogeneous(True)

        kitty_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.kitty_label = Gtk.Label(label="Terminal (Kitty)", xalign=0)
        self.kitty_label.add_css_class("pv-section-tag")
        kitty_col.append(self.kitty_label)
        kitty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        kitty_box.add_css_class("pv-kitty")
        kitty_box.add_css_class("pv-card-pad")
        kitty_box.append(Gtk.Label(label="~/config ❯ hyprctl", xalign=0))
        k_sub = Gtk.Label(label="Hyprland 0.57.2\nIntel UHD 1080p", xalign=0)
        k_sub.add_css_class("pv-muted")
        kitty_box.append(k_sub)
        kitty_col.append(kitty_box)
        bot_grid.append(kitty_col)

        thunar_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.thunar_label = Gtk.Label(label="Files (Thunar)", xalign=0)
        self.thunar_label.add_css_class("pv-section-tag")
        thunar_col.append(self.thunar_label)
        thunar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        thunar_box.add_css_class("pv-thunar")
        thunar_box.add_css_class("pv-card-pad")
        th_hdr = Gtk.Label(label="Home  /  Pictures", xalign=0)
        th_hdr.add_css_class("pv-bold")
        th_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        th_side = Gtk.Label(label="Home\nDocs\nWall", xalign=0)
        th_side.add_css_class("pv-muted")
        th_files = Gtk.Label(label="󰉋 hypr\n󰉋 waybar\n󰈙 notes.md", xalign=0)
        th_row.append(th_side)
        th_row.append(th_files)
        thunar_box.append(th_hdr)
        thunar_box.append(th_row)
        thunar_col.append(thunar_box)
        bot_grid.append(thunar_col)

        stack_box.append(bot_grid)

        scroll.set_child(stack_box)
        overlay.add_overlay(scroll)
        self.append(overlay)

        self._provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, self._provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
            )

    def _pill_box(self, cls: str, items: list[str]) -> Gtk.Box:
        b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        b.add_css_class(cls)
        b.add_css_class("pv-waybar-pill")
        for idx, text in enumerate(items):
            lbl = Gtk.Label(label=text)
            if idx == 1 and cls == "pv-waybar" and text == "1":
                lbl.add_css_class("pv-accent")
            b.append(lbl)
        return b

    def update_preview(self, profile: ThemeProfile) -> None:
        g = profile.global_style

        def label_for(tid: str, base: str) -> str:
            if tid == "kitty":
                return f"{base} · Unchanged (Disabled)"
            cfg = profile.targets.get(tid)
            if cfg and cfg.mode == "keep_existing":
                return f"{base} · Keep Existing"
            eff = profile.effective_style(tid) or g
            pname = PRESET_META[eff.preset]["name"]
            return f"{base} · {pname}"

        self.wb_label.set_text(label_for("waybar", "Waybar"))
        self.sw_label.set_text(label_for("swaync", "SwayNC"))
        self.rofi_label.set_text(label_for("rofi_launcher", "Launcher"))
        self.emoji_label.set_text(label_for("rofi_emoji", "Emoji"))
        self.kitty_label.set_text(label_for("kitty", "Kitty"))
        self.thunar_label.set_text(label_for("thunar", "Thunar"))

        kitty_fixed = ThemeStyleSettings(
            preset="flat_transparency",
            tint_color="#131517",
            background_opacity=0.88,
            blur_strength=0.0,
            border_opacity=0.16,
            corner_radius=15,
            shadow_strength=0.2,
            accent_color="#89b8fa",
        )
        css_parts = [
            _preview_css_for_class("pv-waybar", profile.effective_style("waybar"), g),
            _preview_css_for_class("pv-swaync", profile.effective_style("swaync"), g),
            _preview_css_for_class("pv-rofi", profile.effective_style("rofi_launcher"), g),
            _preview_css_for_class("pv-emoji", profile.effective_style("rofi_emoji"), g),
            _preview_css_for_class("pv-kitty", kitty_fixed, kitty_fixed),
            _preview_css_for_class("pv-thunar", profile.effective_style("thunar"), g),
        ]
        self._provider.load_from_data("\n".join(css_parts).encode("utf-8"))
