"""GTK4 + Libadwaita GUI for Hypr Theme Manager."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gio, Gtk

from .applier import apply_profile, has_previous_backup, restore_previous_theme
from .generators import build_plan, hex_to_rgb
from .inspector import DesktopTarget, SystemInfo, inspect_system
from .models import (
    GRADIENT_DIRECTIONS,
    IRIDESCENT_PALETTES,
    PRESET_IDS,
    PRESET_META,
    ProfileStore,
    TargetConfig,
    ThemeProfile,
    ThemeStyleSettings,
    preset_defaults,
    slugify,
)
from .previews import PreviewPanel

APP_CSS = """
.htm-window {
  background-color: rgba(19, 22, 29, 0.90);
  color: #eceff4;
}

.htm-sidebar {
  background-color: rgba(14, 16, 22, 0.72);
  border-right: 1px solid rgba(255, 255, 255, 0.08);
}

.htm-card {
  background-color: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-top-color: rgba(255, 255, 255, 0.16);
  border-radius: 14px;
  padding: 12px;
}

.htm-preset-card {
  background-color: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 12px;
  padding: 10px;
  transition: background-color 120ms ease-out, border-color 120ms ease-out;
}

.htm-preset-card:hover {
  background-color: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.18);
}

.htm-preset-selected {
  background-color: rgba(122, 162, 247, 0.18);
  border-color: rgba(122, 162, 247, 0.65);
}

.htm-preset-swatch {
  min-height: 28px;
  border-radius: 8px;
  margin-bottom: 6px;
}

.swatch-flat_transparency {
  background-color: rgba(18, 20, 24, 0.74);
  border: 1px solid rgba(255, 255, 255, 0.14);
}
.swatch-tinted_glass {
  background-color: rgba(22, 27, 38, 0.56);
  border: 1px solid rgba(255, 255, 255, 0.18);
}
.swatch-clear_glass {
  background-color: rgba(20, 24, 32, 0.22);
  border: 1px solid rgba(255, 255, 255, 0.28);
}
.swatch-liquid_glass {
  background-color: rgba(14, 16, 20, 0.26);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-top-color: rgba(255, 255, 255, 0.30);
}
.swatch-liquid_glass_gradient {
  background-image: linear-gradient(135deg, rgba(26, 37, 61, 0.45), rgba(36, 29, 56, 0.42), rgba(22, 40, 54, 0.45));
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-top-color: rgba(255, 255, 255, 0.30);
}
.swatch-iridescent_glass {
  background-image: linear-gradient(130deg, rgba(94, 234, 212, 0.16), rgba(167, 139, 250, 0.12), rgba(56, 189, 248, 0.16));
  border: 1px solid rgba(167, 139, 250, 0.42);
  border-top-color: rgba(94, 234, 212, 0.58);
}

.htm-preview-pane {
  background-color: rgba(14, 16, 22, 0.65);
  border-left: 1px solid rgba(255, 255, 255, 0.08);
  padding: 12px;
}

.htm-preview-stage {
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.10);
}

.htm-preview-fallback-bg {
  background-image: linear-gradient(135deg, #1b2436, #2b213a, #19303b);
}

.pv-section-tag {
  font-size: 10.5px;
  font-weight: 600;
  color: #cbd5e1;
}

.pv-card-pad {
  padding: 8px 10px;
}

.pv-waybar-pill {
  padding: 4px 10px;
}

.pv-bold {
  font-weight: 700;
}

.htm-bottom-bar {
  background-color: rgba(14, 16, 22, 0.85);
  border-top: 1px solid rgba(255, 255, 255, 0.10);
  padding: 10px 14px;
}

.htm-dep-box {
  background-color: rgba(122, 162, 247, 0.10);
  border: 1px solid rgba(122, 162, 247, 0.25);
  border-radius: 10px;
  padding: 8px 10px;
}
"""


def _hex_to_rgba(hex_color: str) -> Gdk.RGBA:
    r, g, b = hex_to_rgb(hex_color)
    c = Gdk.RGBA()
    c.red = r / 255.0
    c.green = g / 255.0
    c.blue = b / 255.0
    c.alpha = 1.0
    return c


def _rgba_to_hex(rgba: Gdk.RGBA) -> str:
    r = max(0, min(255, int(round(rgba.red * 255))))
    g = max(0, min(255, int(round(rgba.green * 255))))
    b = max(0, min(255, int(round(rgba.blue * 255))))
    return f"#{r:02x}{g:02x}{b:02x}"


class StyleEditorWidget(Gtk.Box):
    """Reusable capability-aware editor for Global or Per-App ThemeStyleSettings."""

    def __init__(
        self,
        *,
        on_change: Callable[[], None],
        supports_gradient: bool = True,
        supports_iridescent: bool = True,
        supports_blur: bool = True,
        supports_border: bool = True,
        supports_radius: bool = True,
        supports_shadow: bool = True,
        supports_opacity: bool = True,
        show_lightweight: bool = True,
        unsupported_notes: dict[str, str] | None = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.on_change = on_change
        self.supports_gradient = supports_gradient
        self.supports_iridescent = supports_iridescent
        self._syncing = False
        self._style: ThemeStyleSettings = preset_defaults("liquid_glass")
        self._notes = unsupported_notes or {}

        self._color_dialog = Gtk.ColorDialog()
        self._color_dialog.set_with_alpha(False)

        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        grid.set_column_homogeneous(False)
        self.append(grid)
        row = 0

        def add_row(label: str, widget: Gtk.Widget, note: str = "") -> None:
            nonlocal row
            lbl = Gtk.Label(label=label, xalign=0)
            lbl.set_size_request(150, -1)
            widget.set_hexpand(True)
            grid.attach(lbl, 0, row, 1, 1)
            grid.attach(widget, 1, row, 1, 1)
            row += 1
            if note:
                nl = Gtk.Label(label=note, xalign=0, wrap=True)
                nl.add_css_class("caption")
                nl.add_css_class("dim-label")
                grid.attach(nl, 1, row, 1, 1)
                row += 1

        # Tint color
        self.tint_btn = Gtk.ColorDialogButton(dialog=self._color_dialog)
        self.tint_btn.set_halign(Gtk.Align.START)
        self.tint_btn.connect("notify::rgba", self._on_tint_changed)
        add_row("Surface Tint", self.tint_btn)

        # Accent color
        self.accent_btn = Gtk.ColorDialogButton(dialog=self._color_dialog)
        self.accent_btn.set_halign(Gtk.Align.START)
        self.accent_btn.connect("notify::rgba", self._on_accent_changed)
        add_row("Accent Color", self.accent_btn)

        # Background Opacity
        self.opacity_scale = self._make_scale(0.05, 0.95, 0.01, self._on_opacity_changed)
        if supports_opacity:
            add_row("Background Opacity", self.opacity_scale)

        # Blur Strength
        self.blur_scale = self._make_scale(0.0, 1.0, 0.05, self._on_blur_changed)
        if supports_blur:
            add_row("Blur / Diffusion", self.blur_scale, self._notes.get("refraction", ""))

        # Border Opacity
        self.border_scale = self._make_scale(0.0, 0.85, 0.02, self._on_border_changed)
        if supports_border:
            add_row("Border Opacity", self.border_scale, self._notes.get("border_opacity", ""))

        # Corner Radius
        self.radius_scale = self._make_scale(0, 24, 1, self._on_radius_changed, digits=0)
        if supports_radius:
            add_row("Corner Radius (px)", self.radius_scale)

        # Shadow Strength
        self.shadow_scale = self._make_scale(0.0, 1.0, 0.05, self._on_shadow_changed)
        if supports_shadow:
            add_row("Shadow Strength", self.shadow_scale)

        # Lightweight mode
        self.lightweight_switch = Gtk.Switch()
        self.lightweight_switch.set_halign(Gtk.Align.START)
        self.lightweight_switch.connect("state-set", self._on_lightweight_toggled)
        if show_lightweight:
            add_row(
                "Lightweight Mode",
                self.lightweight_switch,
                "Uses static gradients and 1-pass Kawase/no refraction for lower Intel UHD GPU & battery usage.",
            )

        # Conditional Gradient Controls
        self.gradient_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.gradient_box.add_css_class("htm-card")
        g_hdr = Gtk.Label(label="Gradient Stops & Direction", xalign=0)
        g_hdr.add_css_class("heading")
        self.gradient_box.append(g_hdr)

        g_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.three_stops_chk = Gtk.CheckButton(label="3 Color Stops")
        self.three_stops_chk.connect("toggled", self._on_stops_count_toggled)
        self.stop1_btn = Gtk.ColorDialogButton(dialog=self._color_dialog)
        self.stop2_btn = Gtk.ColorDialogButton(dialog=self._color_dialog)
        self.stop3_btn = Gtk.ColorDialogButton(dialog=self._color_dialog)
        self.stop1_btn.connect("notify::rgba", self._on_stop_color_changed)
        self.stop2_btn.connect("notify::rgba", self._on_stop_color_changed)
        self.stop3_btn.connect("notify::rgba", self._on_stop_color_changed)

        self.dir_dropdown = Gtk.DropDown.new_from_strings(GRADIENT_DIRECTIONS)
        self.dir_dropdown.connect("notify::selected", self._on_dir_changed)

        g_row.append(self.three_stops_chk)
        g_row.append(self.stop1_btn)
        g_row.append(self.stop2_btn)
        g_row.append(self.stop3_btn)
        g_row.append(Gtk.Label(label="Direction:"))
        g_row.append(self.dir_dropdown)
        self.gradient_box.append(g_row)
        self.append(self.gradient_box)

        # Conditional Iridescent Edge Palette
        self.irid_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.irid_box.add_css_class("htm-card")
        self.irid_box.append(Gtk.Label(label="Iridescent Edge Accents:"))
        self._irid_keys = list(IRIDESCENT_PALETTES.keys())
        self.irid_dropdown = Gtk.DropDown.new_from_strings(
            ["Cyan / Violet", "Violet / Amber", "Cyan / Amber"]
        )
        self.irid_dropdown.connect("notify::selected", self._on_irid_changed)
        self.irid_box.append(self.irid_dropdown)
        self.append(self.irid_box)

        # Note unsupported features explicitly when hidden
        hidden_notes = []
        if not supports_shadow and "shadow" in self._notes:
            hidden_notes.append(f"• Shadow: {self._notes['shadow']}")
        if not supports_gradient and "gradient" in self._notes:
            hidden_notes.append(f"• Gradient: {self._notes['gradient']}")
        if not supports_iridescent and "iridescent_edge" in self._notes:
            hidden_notes.append(f"• Iridescent Edge: {self._notes['iridescent_edge']}")
        if "requires_reopen" in self._notes:
            hidden_notes.append(f"• Reload: {self._notes['requires_reopen']}")
        if hidden_notes:
            nl = Gtk.Label(label="\n".join(hidden_notes), xalign=0, wrap=True)
            nl.add_css_class("caption")
            nl.add_css_class("dim-label")
            self.append(nl)

    def _make_scale(
        self, lo: float, hi: float, step: float, cb: Callable, digits: int = 2
    ) -> Gtk.Scale:
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_digits(digits)
        sc.set_draw_value(True)
        sc.set_value_pos(Gtk.PositionType.RIGHT)
        sc.connect("value-changed", cb)
        return sc

    def bind_style(self, style: ThemeStyleSettings) -> None:
        self._syncing = True
        self._style = style
        self.tint_btn.set_rgba(_hex_to_rgba(style.tint_color))
        self.accent_btn.set_rgba(_hex_to_rgba(style.accent_color))
        self.opacity_scale.set_value(style.background_opacity)
        self.blur_scale.set_value(style.blur_strength)
        self.border_scale.set_value(style.border_opacity)
        self.radius_scale.set_value(style.corner_radius)
        self.shadow_scale.set_value(style.shadow_strength)
        self.lightweight_switch.set_active(style.lightweight_mode)

        has_3 = len(style.gradient_stops) >= 3
        self.three_stops_chk.set_active(has_3)
        self.stop1_btn.set_rgba(_hex_to_rgba(style.gradient_stops[0]))
        self.stop2_btn.set_rgba(_hex_to_rgba(style.gradient_stops[1]))
        self.stop3_btn.set_rgba(_hex_to_rgba(style.gradient_stops[2] if has_3 else "#162836"))
        self.stop3_btn.set_visible(has_3)

        if style.gradient_direction in GRADIENT_DIRECTIONS:
            self.dir_dropdown.set_selected(GRADIENT_DIRECTIONS.index(style.gradient_direction))
        if style.iridescent_palette in self._irid_keys:
            self.irid_dropdown.set_selected(self._irid_keys.index(style.iridescent_palette))

        self.gradient_box.set_visible(self.supports_gradient and style.preset == "liquid_glass_gradient")
        self.irid_box.set_visible(self.supports_iridescent and style.preset == "iridescent_glass")
        self._syncing = False

    def _emit(self) -> None:
        if not self._syncing:
            self.on_change()

    def _on_tint_changed(self, btn: Gtk.ColorDialogButton, _pspec: object) -> None:
        if self._syncing:
            return
        self._style.tint_color = _rgba_to_hex(btn.get_rgba())
        self._emit()

    def _on_accent_changed(self, btn: Gtk.ColorDialogButton, _pspec: object) -> None:
        if self._syncing:
            return
        self._style.accent_color = _rgba_to_hex(btn.get_rgba())
        self._emit()

    def _on_opacity_changed(self, sc: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._style.background_opacity = round(sc.get_value(), 2)
        self._emit()

    def _on_blur_changed(self, sc: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._style.blur_strength = round(sc.get_value(), 2)
        self._emit()

    def _on_border_changed(self, sc: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._style.border_opacity = round(sc.get_value(), 2)
        self._emit()

    def _on_radius_changed(self, sc: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._style.corner_radius = int(round(sc.get_value()))
        self._emit()

    def _on_shadow_changed(self, sc: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._style.shadow_strength = round(sc.get_value(), 2)
        self._emit()

    def _on_lightweight_toggled(self, _sw: Gtk.Switch, state: bool) -> bool:
        if not self._syncing:
            self._style.lightweight_mode = state
            self._emit()
        return False

    def _on_stops_count_toggled(self, chk: Gtk.CheckButton) -> None:
        if self._syncing:
            return
        has_3 = chk.get_active()
        self.stop3_btn.set_visible(has_3)
        s1 = _rgba_to_hex(self.stop1_btn.get_rgba())
        s2 = _rgba_to_hex(self.stop2_btn.get_rgba())
        s3 = _rgba_to_hex(self.stop3_btn.get_rgba())
        self._style.gradient_stops = [s1, s2, s3] if has_3 else [s1, s2]
        self._emit()

    def _on_stop_color_changed(self, _btn: Gtk.ColorDialogButton, _pspec: object) -> None:
        if self._syncing:
            return
        s1 = _rgba_to_hex(self.stop1_btn.get_rgba())
        s2 = _rgba_to_hex(self.stop2_btn.get_rgba())
        s3 = _rgba_to_hex(self.stop3_btn.get_rgba())
        self._style.gradient_stops = [s1, s2, s3] if self.three_stops_chk.get_active() else [s1, s2]
        self._emit()

    def _on_dir_changed(self, dd: Gtk.DropDown, _pspec: object) -> None:
        if self._syncing:
            return
        idx = dd.get_selected()
        if 0 <= idx < len(GRADIENT_DIRECTIONS):
            self._style.gradient_direction = GRADIENT_DIRECTIONS[idx]
            self._emit()

    def _on_irid_changed(self, dd: Gtk.DropDown, _pspec: object) -> None:
        if self._syncing:
            return
        idx = dd.get_selected()
        if 0 <= idx < len(self._irid_keys):
            self._style.iridescent_palette = self._irid_keys[idx]
            self._emit()


class ThemeManagerWindow(Adw.ApplicationWindow):
    """Main three-pane theme manager window."""

    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="Hypr Theme Manager")
        self.set_default_size(1140, 700)
        self.set_size_request(860, 560)
        self.add_css_class("htm-window")

        self.sysinfo: SystemInfo = inspect_system()
        self.store = ProfileStore()
        installed_ids = [tid for tid, t in self.sysinfo.targets.items() if t.installed]
        self.store.ensure_seed_profiles(installed_ids)

        self.applied_profile: ThemeProfile = self.store.load_active_profile(installed_ids)
        self.pending_profile: ThemeProfile = self.applied_profile.clone()
        self._syncing = False
        self._preset_cards: dict[str, Gtk.Button] = {}
        self._app_widgets: dict[str, dict[str, object]] = {}

        self._install_css()
        self._build_ui()
        self._refresh_all()

    def _install_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS.encode("utf-8"))
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # HeaderBar
        hdr = Adw.HeaderBar()
        hdr.set_title_widget(Gtk.Label(label="Hypr Theme Manager · Optical & Glass Studio"))
        root.append(hdr)

        # Main 3-area layout: Sidebar | Settings Stack | Simulated Preview
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        body.set_vexpand(True)

        # 1. Sidebar
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sidebar.set_size_request(220, -1)
        sidebar.add_css_class("htm-sidebar")
        sidebar.set_margin_top(0)
        sidebar.set_margin_bottom(0)

        self.nav_list = Gtk.ListBox()
        self.nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.nav_list.add_css_class("navigation-sidebar")
        nav_items = [
            ("global", "Global Theme"),
            ("apps", "Applications"),
            ("custom", "Custom Themes"),
            ("profiles", "Saved Profiles"),
        ]
        for pid, title in nav_items:
            row = Gtk.ListBoxRow()
            row.set_name(pid)
            lbl = Gtk.Label(label=title, xalign=0)
            lbl.set_margin_top(8)
            lbl.set_margin_bottom(8)
            lbl.set_margin_start(10)
            lbl.set_margin_end(10)
            row.set_child(lbl)
            self.nav_list.append(row)
        self.nav_list.connect("row-selected", self._on_nav_selected)
        sidebar.append(self.nav_list)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)

        # System Capabilities Summary Card
        sys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sys_card.add_css_class("htm-card")
        sys_card.set_margin_start(10)
        sys_card.set_margin_end(10)
        sys_card.set_margin_bottom(10)
        sys_hdr = Gtk.Label(label="Inspected Environment", xalign=0)
        sys_hdr.add_css_class("heading")
        acrylic_str = "Acrylic + Kawase" if self.sysinfo.supports_acrylic else "Kawase only"
        installed_cnt = sum(1 for t in self.sysinfo.targets.values() if t.installed)
        sys_body = Gtk.Label(
            label=(
                f"Hyprland {self.sysinfo.hyprland_version}\n"
                f"Syntax: {self.sysinfo.hyprland_syntax}\n"
                f"Blur: {acrylic_str}\n"
                f"RAM: {self.sysinfo.ram_total_mb} MB\n"
                f"Targets detected: {installed_cnt}"
            ),
            xalign=0,
            wrap=True,
        )
        sys_body.add_css_class("caption")
        sys_body.add_css_class("dim-label")
        sys_card.append(sys_hdr)
        sys_card.append(sys_body)
        sidebar.append(sys_card)

        body.append(sidebar)

        # 2. Center Settings Panel
        center_scroll = Gtk.ScrolledWindow()
        center_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        center_scroll.set_hexpand(True)
        center_scroll.set_vexpand(True)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_margin_top(14)
        self.stack.set_margin_bottom(14)
        self.stack.set_margin_start(16)
        self.stack.set_margin_end(16)

        self.stack.add_named(self._build_global_page(), "global")
        self.stack.add_named(self._build_apps_page(), "apps")
        self.stack.add_named(self._build_custom_page(), "custom")
        self.stack.add_named(self._build_profiles_page(), "profiles")
        center_scroll.set_child(self.stack)
        body.append(center_scroll)

        # 3. Right Live Simulated Preview
        self.preview_panel = PreviewPanel()
        body.append(self.preview_panel)

        root.append(body)

        # Persistent Bottom Action Bar
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bar.add_css_class("htm-bottom-bar")

        self.status_label = Gtk.Label(label="No pending changes", xalign=0)
        self.status_label.set_hexpand(True)
        self.status_label.add_css_class("dim-label")

        self.restore_btn = Gtk.Button(label="Restore Previous Theme")
        self.restore_btn.connect("clicked", self._on_restore_clicked)

        self.reset_btn = Gtk.Button(label="Reset Changes")
        self.reset_btn.connect("clicked", self._on_reset_clicked)

        self.save_btn = Gtk.Button(label="Save Profile")
        self.save_btn.connect("clicked", self._on_save_profile_clicked)

        self.apply_btn = Gtk.Button(label="Apply Theme")
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self._on_apply_clicked)

        bar.append(self.status_label)
        bar.append(self.restore_btn)
        bar.append(self.reset_btn)
        bar.append(self.save_btn)
        bar.append(self.apply_btn)
        root.append(bar)

        self.set_content(root)
        self.nav_list.select_row(self.nav_list.get_row_at_index(0))

    def _build_global_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)

        hdr = Gtk.Label(label="Global Theme Presets", xalign=0)
        hdr.add_css_class("title-3")
        box.append(hdr)

        sub = Gtk.Label(
            label="Selecting a preset updates pending settings and the simulated preview only. Nothing changes on your desktop until Apply Theme.",
            xalign=0,
            wrap=True,
        )
        sub.add_css_class("dim-label")
        box.append(sub)

        flow = Gtk.FlowBox()
        flow.set_max_children_per_line(3)
        flow.set_min_children_per_line(2)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_column_spacing(10)
        flow.set_row_spacing(10)

        for pid in PRESET_IDS:
            meta = PRESET_META[pid]
            card_btn = Gtk.Button()
            card_btn.add_css_class("htm-preset-card")
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            swatch = Gtk.Box()
            swatch.add_css_class("htm-preset-swatch")
            swatch.add_css_class(f"swatch-{pid}")
            t_lbl = Gtk.Label(label=meta["name"], xalign=0)
            t_lbl.add_css_class("heading")
            d_lbl = Gtk.Label(label=meta["tagline"], xalign=0, wrap=True)
            d_lbl.add_css_class("caption")
            d_lbl.add_css_class("dim-label")
            inner.append(swatch)
            inner.append(t_lbl)
            inner.append(d_lbl)
            card_btn.set_child(inner)
            card_btn.connect("clicked", self._on_preset_clicked, pid)
            self._preset_cards[pid] = card_btn
            flow.append(card_btn)

        box.append(flow)

        # Global controls card
        ctrl_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        ctrl_card.add_css_class("htm-card")
        ctrl_hdr = Gtk.Label(label="Global Optical & Surface Parameters", xalign=0)
        ctrl_hdr.add_css_class("title-4")
        ctrl_card.append(ctrl_hdr)

        self.global_editor = StyleEditorWidget(
            on_change=self._on_pending_modified,
            supports_gradient=True,
            supports_iridescent=True,
            supports_blur=True,
            supports_border=True,
            supports_radius=True,
            supports_shadow=True,
            supports_opacity=True,
            show_lightweight=True,
            unsupported_notes={
                "refraction": (
                    "Hyprland Acrylic edges enabled when Blur > 0 & Lightweight Mode is off."
                    if self.sysinfo.supports_acrylic
                    else "Acrylic unavailable; Kawase blur used."
                )
            },
        )
        ctrl_card.append(self.global_editor)

        # Adaptive wallpaper tint integration toggle
        wp_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        wp_lbl_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        wp_lbl_box.set_hexpand(True)
        wp_lbl = Gtk.Label(label="Adaptive Wallpaper Tint (wallpaper-theme.py)", xalign=0)
        wp_sub = Gtk.Label(
            label="When disabled, wallpaper changes will not overwrite your Theme Manager colors.",
            xalign=0,
            wrap=True,
        )
        wp_sub.add_css_class("caption")
        wp_sub.add_css_class("dim-label")
        wp_lbl_box.append(wp_lbl)
        wp_lbl_box.append(wp_sub)
        self.adaptive_wp_switch = Gtk.Switch()
        self.adaptive_wp_switch.set_valign(Gtk.Align.CENTER)
        self.adaptive_wp_switch.connect("state-set", self._on_adaptive_wp_toggled)
        wp_row.append(wp_lbl_box)
        wp_row.append(self.adaptive_wp_switch)
        ctrl_card.append(wp_row)

        box.append(ctrl_card)
        return box

    def _build_apps_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        hdr = Gtk.Label(label="Application-Specific Themes", xalign=0)
        hdr.add_css_class("title-3")
        box.append(hdr)

        dep_banner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        dep_banner.add_css_class("htm-dep-box")
        dep_banner.append(
            Gtk.Label(
                label="Shared Compositor Dependencies: Hyprland's blur variant (Acrylic vs Kawase) is global across blurred surfaces. All Rofi menus (App Launcher, Emoji Picker, Clipboard, Wallpaper) share the '^rofi$' compositor blur layer, while their .rasi colors/gradients/borders stay independent.",
                xalign=0,
                wrap=True,
            )
        )
        box.append(dep_banner)

        for tid, target in self.sysinfo.targets.items():
            if not target.installed:
                continue
            card = self._build_single_app_card(target)
            box.append(card)

        return box

    def _build_single_app_card(self, target: DesktopTarget) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("htm-card")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info.set_hexpand(True)
        ver_txt = f" ({target.version})" if target.version else ""
        title = Gtk.Label(label=f"{target.name}{ver_txt} · {target.category}", xalign=0)
        title.add_css_class("heading")
        files_txt = ", ".join(p.name for p in target.config_files)
        sub = Gtk.Label(label=f"Files: {files_txt} · Reload: {target.reload_method}", xalign=0, wrap=True)
        sub.add_css_class("caption")
        sub.add_css_class("dim-label")
        info.append(title)
        info.append(sub)

        mode_dd = Gtk.DropDown.new_from_strings(
            ["Follow Global Theme", "Choose Its Own Theme", "Keep Existing Appearance"]
        )
        mode_dd.set_valign(Gtk.Align.CENTER)
        if target.id == "kitty":
            mode_dd.set_selected(2)
            mode_dd.set_sensitive(False)
            mode_dd.set_tooltip_text("Disabled: Kitty always keeps its own configuration across all themes.")
        else:
            mode_dd.connect("notify::selected", self._on_app_mode_changed, target.id)
        top.append(info)
        top.append(mode_dd)
        card.append(top)

        if target.capabilities.shared_dependencies:
            dep_lbl = Gtk.Label(
                label="Dependencies: " + " | ".join(target.capabilities.shared_dependencies),
                xalign=0,
                wrap=True,
            )
            dep_lbl.add_css_class("caption")
            dep_lbl.add_css_class("dim-label")
            card.append(dep_lbl)

        # Custom override container (visible only when mode == custom)
        custom_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        preset_row.append(Gtk.Label(label="Style Preset:"))
        preset_dd = Gtk.DropDown.new_from_strings([PRESET_META[p]["name"] for p in PRESET_IDS])
        preset_dd.connect("notify::selected", self._on_app_preset_changed, target.id)
        preset_row.append(preset_dd)
        custom_box.append(preset_row)

        caps = target.capabilities
        editor = StyleEditorWidget(
            on_change=self._on_pending_modified,
            supports_gradient=caps.supports_gradient,
            supports_iridescent=caps.supports_iridescent_edge,
            supports_blur=caps.supports_blur,
            supports_border=caps.supports_border_opacity,
            supports_radius=caps.supports_corner_radius,
            supports_shadow=caps.supports_shadow,
            supports_opacity=caps.supports_opacity,
            show_lightweight=False,
            unsupported_notes=caps.unsupported_notes,
        )
        custom_box.append(editor)
        card.append(custom_box)

        self._app_widgets[target.id] = {
            "mode_dd": mode_dd,
            "preset_dd": preset_dd,
            "custom_box": custom_box,
            "editor": editor,
        }
        return card

    def _build_custom_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        hdr = Gtk.Label(label="Custom Combined Theme Builder", xalign=0)
        hdr.add_css_class("title-3")
        box.append(hdr)

        desc = Gtk.Label(
            label="Combine different presets and per-application overrides into a named custom profile stored in ~/.config/hypr-theme-manager/profiles/.",
            xalign=0,
            wrap=True,
        )
        desc.add_css_class("dim-label")
        box.append(desc)

        meta_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        meta_card.add_css_class("htm-card")
        meta_card.append(Gtk.Label(label="Profile Name", xalign=0))
        self.profile_name_entry = Gtk.Entry()
        self.profile_name_entry.connect("changed", self._on_profile_meta_changed)
        meta_card.append(self.profile_name_entry)

        meta_card.append(Gtk.Label(label="Description", xalign=0))
        self.profile_desc_entry = Gtk.Entry()
        self.profile_desc_entry.connect("changed", self._on_profile_meta_changed)
        meta_card.append(self.profile_desc_entry)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        save_as_btn = Gtk.Button(label="Save As New Profile")
        save_as_btn.connect("clicked", self._on_save_as_clicked)
        mixed_btn = Gtk.Button(label="Load Example Mixed Combination")
        mixed_btn.connect("clicked", self._on_load_mixed_example)
        btn_row.append(save_as_btn)
        btn_row.append(mixed_btn)
        meta_card.append(btn_row)
        box.append(meta_card)

        self.custom_summary_label = Gtk.Label(label="", xalign=0, wrap=True)
        self.custom_summary_label.add_css_class("htm-card")
        box.append(self.custom_summary_label)

        return box

    def _build_profiles_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        hdr = Gtk.Label(label="Saved Profiles", xalign=0)
        hdr.add_css_class("title-3")
        box.append(hdr)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        imp_btn = Gtk.Button(label="Import JSON")
        imp_btn.connect("clicked", self._on_import_profile_clicked)
        exp_btn = Gtk.Button(label="Export Active JSON")
        exp_btn.connect("clicked", self._on_export_profile_clicked)
        actions.append(imp_btn)
        actions.append(exp_btn)
        box.append(actions)

        self.profiles_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(self.profiles_list_box)
        return box

    def _refresh_profiles_list(self) -> None:
        child = self.profiles_list_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.profiles_list_box.remove(child)
            child = nxt

        for prof in self.store.list_profiles():
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.add_css_class("htm-card")

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            info.set_hexpand(True)
            t = Gtk.Label(label=f"{prof.name} (v{prof.schema_version})", xalign=0)
            t.add_css_class("heading")
            d = Gtk.Label(label=prof.description or f"Global: {PRESET_META[prof.global_style.preset]['name']}", xalign=0, wrap=True)
            d.add_css_class("caption")
            d.add_css_class("dim-label")
            info.append(t)
            info.append(d)

            load_b = Gtk.Button(label="Load")
            load_b.connect("clicked", self._on_load_saved_profile, prof)
            dup_b = Gtk.Button(label="Duplicate")
            dup_b.connect("clicked", self._on_dup_saved_profile, prof)
            ren_b = Gtk.Button(label="Rename")
            ren_b.connect("clicked", self._on_rename_saved_profile, prof)
            del_b = Gtk.Button(label="Delete")
            del_b.add_css_class("destructive-action")
            del_b.connect("clicked", self._on_delete_saved_profile, prof)

            card.append(info)
            card.append(load_b)
            card.append(dup_b)
            card.append(ren_b)
            card.append(del_b)
            self.profiles_list_box.append(card)

    def _refresh_all(self) -> None:
        self._syncing = True
        g = self.pending_profile.global_style
        for pid, btn in self._preset_cards.items():
            if pid == g.preset:
                btn.add_css_class("htm-preset-selected")
            else:
                btn.remove_css_class("htm-preset-selected")

        self.global_editor.bind_style(g)
        self.adaptive_wp_switch.set_active(self.pending_profile.adaptive_wallpaper_tint)

        mode_map = {"follow_global": 0, "custom": 1, "keep_existing": 2}
        for tid, wdict in self._app_widgets.items():
            tcfg = self.pending_profile.targets.setdefault(tid, TargetConfig(mode="follow_global"))
            if tid == "kitty":
                tcfg.mode = "keep_existing"
            mode_dd: Gtk.DropDown = wdict["mode_dd"]  # type: ignore[assignment]
            preset_dd: Gtk.DropDown = wdict["preset_dd"]  # type: ignore[assignment]
            custom_box: Gtk.Box = wdict["custom_box"]  # type: ignore[assignment]
            editor: StyleEditorWidget = wdict["editor"]  # type: ignore[assignment]

            mode_dd.set_selected(mode_map.get(tcfg.mode, 0))
            custom_box.set_visible(tcfg.mode == "custom")
            if tcfg.style.preset in PRESET_IDS:
                preset_dd.set_selected(PRESET_IDS.index(tcfg.style.preset))
            editor.bind_style(tcfg.style)

        self.profile_name_entry.set_text(self.pending_profile.name)
        self.profile_desc_entry.set_text(self.pending_profile.description)
        self._update_custom_summary()
        self._refresh_profiles_list()
        self.preview_panel.update_preview(self.pending_profile)
        self._syncing = False
        self._update_action_bar()

    def _update_custom_summary(self) -> None:
        lines = [f"Global Base: {PRESET_META[self.pending_profile.global_style.preset]['name']}"]
        for tid, target in self.sysinfo.targets.items():
            if not target.installed:
                continue
            tcfg = self.pending_profile.targets.get(tid, TargetConfig())
            if tcfg.mode == "follow_global":
                lines.append(f"• {target.name}: Follow Global")
            elif tcfg.mode == "keep_existing":
                lines.append(f"• {target.name}: Keep Existing")
            else:
                lines.append(f"• {target.name}: {PRESET_META[tcfg.style.preset]['name']} (Custom)")
        self.custom_summary_label.set_text("\n".join(lines))

    def _has_pending_changes(self) -> bool:
        a = self.applied_profile.to_dict()
        p = self.pending_profile.to_dict()
        a.pop("updated_at", None)
        p.pop("updated_at", None)
        return json.dumps(a, sort_keys=True) != json.dumps(p, sort_keys=True)

    def _update_action_bar(self) -> None:
        dirty = self._has_pending_changes()
        self.apply_btn.set_sensitive(dirty)
        self.reset_btn.set_sensitive(dirty)
        self.restore_btn.set_sensitive(has_previous_backup())
        if dirty:
            self.status_label.set_text("Pending changes — preview active (not applied to desktop yet)")
        else:
            self.status_label.set_text(f"Active profile: {self.applied_profile.name} (no pending changes)")

    def _on_pending_modified(self) -> None:
        if self._syncing:
            return
        self._update_custom_summary()
        self.preview_panel.update_preview(self.pending_profile)
        self._update_action_bar()

    def _on_nav_selected(self, _lb: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is not None:
            self.stack.set_visible_child_name(row.get_name())

    def _on_preset_clicked(self, _btn: Gtk.Button, pid: str) -> None:
        lw = self.pending_profile.global_style.lightweight_mode
        self.pending_profile.global_style = preset_defaults(pid)
        self.pending_profile.global_style.lightweight_mode = lw
        self._refresh_all()

    def _on_adaptive_wp_toggled(self, _sw: Gtk.Switch, state: bool) -> bool:
        if not self._syncing:
            self.pending_profile.adaptive_wallpaper_tint = state
            self._on_pending_modified()
        return False

    def _on_app_mode_changed(self, dd: Gtk.DropDown, _pspec: object, tid: str) -> None:
        if self._syncing:
            return
        modes = ["follow_global", "custom", "keep_existing"]
        idx = dd.get_selected()
        if 0 <= idx < len(modes):
            tcfg = self.pending_profile.targets.setdefault(tid, TargetConfig())
            tcfg.mode = modes[idx]
            self._refresh_all()

    def _on_app_preset_changed(self, dd: Gtk.DropDown, _pspec: object, tid: str) -> None:
        if self._syncing:
            return
        idx = dd.get_selected()
        if 0 <= idx < len(PRESET_IDS):
            tcfg = self.pending_profile.targets.setdefault(tid, TargetConfig(mode="custom"))
            tcfg.style = preset_defaults(PRESET_IDS[idx])
            self._refresh_all()

    def _on_profile_meta_changed(self, _entry: Gtk.Entry) -> None:
        if self._syncing:
            return
        self.pending_profile.name = self.profile_name_entry.get_text().strip() or "Custom Profile"
        self.pending_profile.description = self.profile_desc_entry.get_text().strip()
        self._on_pending_modified()

    def _on_load_mixed_example(self, _btn: Gtk.Button) -> None:
        self.pending_profile.name = "Mixed Optical Showcase"
        self.pending_profile.description = "Waybar Gradient, Rofi Tinted, Emoji Iridescent, Kitty Flat, Thunar Clear"
        self.pending_profile.targets["waybar"] = TargetConfig("custom", preset_defaults("liquid_glass_gradient"))
        self.pending_profile.targets["rofi_launcher"] = TargetConfig("custom", preset_defaults("tinted_glass"))
        self.pending_profile.targets["rofi_emoji"] = TargetConfig("custom", preset_defaults("iridescent_glass"))
        self.pending_profile.targets["kitty"] = TargetConfig("keep_existing")
        self.pending_profile.targets["thunar"] = TargetConfig("custom", preset_defaults("clear_glass"))
        self._refresh_all()

    def _on_reset_clicked(self, _btn: Gtk.Button) -> None:
        self.pending_profile = self.applied_profile.clone()
        self._refresh_all()

    def _on_save_profile_clicked(self, _btn: Gtk.Button) -> None:
        if self.pending_profile.id == "active-session":
            self.pending_profile.id = slugify(self.pending_profile.name) or f"profile-{str(uuid.uuid4())[:4]}"
        self.store.save_profile(self.pending_profile)
        self._refresh_profiles_list()
        self._show_info("Profile Saved", f"Saved '{self.pending_profile.name}' (schema v{self.pending_profile.schema_version}).")

    def _on_save_as_clicked(self, _btn: Gtk.Button) -> None:
        self._prompt_text(
            "Save Profile As",
            "Enter a name for the new profile:",
            f"{self.pending_profile.name} Custom",
            self._finish_save_as,
        )

    def _finish_save_as(self, name: str) -> None:
        new_prof = self.pending_profile.clone(new_name=name, new_id=True)
        new_prof.id = f"{slugify(name)}-{str(uuid.uuid4())[:4]}"
        self.pending_profile = new_prof
        self.store.save_profile(new_prof)
        self._refresh_all()

    def _on_load_saved_profile(self, _btn: Gtk.Button, prof: ThemeProfile) -> None:
        self.pending_profile = prof.clone()
        self._refresh_all()

    def _on_dup_saved_profile(self, _btn: Gtk.Button, prof: ThemeProfile) -> None:
        dup = prof.clone(new_name=f"{prof.name} (Copy)", new_id=True)
        dup.id = f"{slugify(dup.name)}-{str(uuid.uuid4())[:4]}"
        self.store.save_profile(dup)
        self._refresh_profiles_list()

    def _on_rename_saved_profile(self, _btn: Gtk.Button, prof: ThemeProfile) -> None:
        def do_rename(new_name: str) -> None:
            prof.name = new_name
            self.store.save_profile(prof)
            if self.pending_profile.id == prof.id:
                self.pending_profile.name = new_name
            self._refresh_all()

        self._prompt_text("Rename Profile", "New profile name:", prof.name, do_rename)

    def _on_delete_saved_profile(self, _btn: Gtk.Button, prof: ThemeProfile) -> None:
        self.store.delete_profile(prof.id)
        self._refresh_profiles_list()

    def _on_export_profile_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_initial_name(f"{slugify(self.pending_profile.name)}.json")

        def on_done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = d.save_finish(res)
                if f and f.get_path():
                    self.store.export_profile(self.pending_profile, Path(f.get_path()))
                    self._show_info("Exported", f"Saved profile JSON to {f.get_path()}")
            except Exception:
                pass

        dialog.save(self, None, on_done)

    def _on_import_profile_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()

        def on_done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = d.open_finish(res)
                if f and f.get_path():
                    prof = self.store.import_profile(Path(f.get_path()))
                    self.pending_profile = prof.clone()
                    self._refresh_all()
                    self._show_info("Imported", f"Imported '{prof.name}' into Saved Profiles.")
            except Exception as exc:
                self._show_info("Import Failed", str(exc))

        dialog.open(self, None, on_done)

    def _on_apply_clicked(self, _btn: Gtk.Button) -> None:
        writes, plan_notes = build_plan(self.pending_profile, self.sysinfo)
        affected_lines = []
        for tid, target in self.sysinfo.targets.items():
            if not target.installed:
                continue
            eff = self.pending_profile.effective_style(tid)
            if eff is None:
                affected_lines.append(f"• {target.name}: Keep Existing (untouched)")
            else:
                affected_lines.append(f"• {target.name}: {PRESET_META[eff.preset]['name']}")

        summary = (
            "Affected Applications:\n"
            + "\n".join(affected_lines)
            + f"\n\nFiles to back up & write: {len(writes)}\n"
            + "Shared Dependencies:\n"
            + "• Hyprland global blur:variant & passes apply to all blurred surfaces.\n"
            + "• All Rofi menus share Hyprland layer namespace '^rofi$'.\n"
            + "• Existing Waybar modules, keybindings, and Pac-Man animation remain preserved."
        )
        if plan_notes:
            summary += "\n\nNotes / Limitations:\n" + "\n".join(f"• {n}" for n in plan_notes)

        dlg = Adw.AlertDialog(heading="Apply Theme to Desktop?", body=summary)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("apply", "Validate, Backup & Apply")
        dlg.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", self._on_apply_confirmed)
        dlg.present(self)

    def _on_apply_confirmed(self, _dlg: Adw.AlertDialog, response: str) -> None:
        if response != "apply":
            return
        res = apply_profile(self.pending_profile, self.sysinfo, self.store)
        if res.success:
            self.applied_profile = self.pending_profile.clone()
            self._update_action_bar()
            body = res.message
            if res.reloaded:
                body += "\n\nReloaded:\n" + "\n".join(f"• {r}" for r in res.reloaded)
            if res.warnings:
                body += "\n\nNotes:\n" + "\n".join(f"• {w}" for w in res.warnings)
            if res.backup_dir:
                body += f"\n\nBackup saved: {res.backup_dir}"
            self._show_info("Theme Applied", body)
        else:
            body = res.message
            if res.errors:
                body += "\n\nDetails:\n" + "\n".join(f"• {e}" for e in res.errors)
            self._show_info("Apply Failed", body)

    def _on_restore_clicked(self, _btn: Gtk.Button) -> None:
        res = restore_previous_theme(self.sysinfo, self.store)
        if res.success:
            installed_ids = [tid for tid, t in self.sysinfo.targets.items() if t.installed]
            self.applied_profile = self.store.load_active_profile(installed_ids)
            self.pending_profile = self.applied_profile.clone()
            self._refresh_all()
            self._show_info("Previous Theme Restored", res.message)
        else:
            self._show_info("Restore Failed", res.message + "\n" + "\n".join(res.errors))

    def _prompt_text(self, title: str, body: str, initial: str, on_ok: Callable[[str], None]) -> None:
        dlg = Adw.AlertDialog(heading=title, body=body)
        entry = Gtk.Entry()
        entry.set_text(initial)
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("ok", "Save")
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def on_resp(_d: Adw.AlertDialog, resp: str) -> None:
            if resp == "ok":
                txt = entry.get_text().strip()
                if txt:
                    on_ok(txt)

        dlg.connect("response", on_resp)
        dlg.present(self)

    def _show_info(self, heading: str, body: str) -> None:
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("ok", "OK")
        dlg.present(self)


class HyprThemeManagerApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="dev.d33.HyprThemeManager", flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_activate(self) -> None:
        win = self.props.active_window
        if not win:
            win = ThemeManagerWindow(self)
        win.present()
