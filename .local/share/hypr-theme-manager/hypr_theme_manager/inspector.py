"""System & capability inspector for Arch Linux + Hyprland desktop components."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TargetCapabilities:
    """Declares what visual/compositor properties a target genuinely supports."""

    supports_opacity: bool = True
    supports_blur: bool = True
    supports_refraction: bool = False
    supports_gradient: bool = False
    supports_border_opacity: bool = True
    supports_corner_radius: bool = True
    supports_shadow: bool = False
    supports_iridescent_edge: bool = False
    requires_reopen: bool = False
    shared_dependencies: list[str] = field(default_factory=list)
    unsupported_notes: dict[str, str] = field(default_factory=dict)


@dataclass
class DesktopTarget:
    """Detected desktop target and its live configuration paths."""

    id: str
    name: str
    category: str
    binary: str
    installed: bool
    version: str
    config_files: list[Path]
    reload_method: str
    capabilities: TargetCapabilities


@dataclass
class SystemInfo:
    """Inspected compositor, hardware, and target application state."""

    hyprland_version: str
    hyprland_config: Path
    hyprland_syntax: str
    blur_variants: dict[str, int]
    supports_acrylic: bool
    supports_kawase: bool
    gpu_summary: str
    ram_total_mb: int
    targets: dict[str, DesktopTarget]
    wallpaper_script: Path | None


def _run_cmd(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=timeout)
        return out.strip()
    except Exception:
        return ""


def _detect_hyprland() -> tuple[str, dict[str, int]]:
    ver_raw = _run_cmd(["hyprctl", "version"])
    ver = "unknown"
    if ver_raw:
        first = ver_raw.splitlines()[0]
        parts = first.split()
        if len(parts) >= 2:
            ver = parts[1]

    variants: dict[str, int] = {"kawase": 0}
    desc_raw = _run_cmd(["hyprctl", "descriptions"])
    if desc_raw:
        try:
            items = json.loads(desc_raw)
            for item in items:
                if item.get("name") == "decoration:blur:variant":
                    for entry in item.get("map") or []:
                        for k, v in entry.items():
                            variants[str(k)] = int(v)
                    break
        except Exception:
            pass
    return ver, variants


def _detect_ram_mb() -> int:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return kb // 1024
    except Exception:
        pass
    return 0


def _detect_gpu() -> str:
    out = _run_cmd(["lspci"])
    for line in out.splitlines():
        if "VGA compatible controller" in line or "Display controller" in line:
            return line.split(":", 2)[-1].strip()
    return "Integrated Graphics"


def inspect_system() -> SystemInfo:
    """Inspect installed Hyprland, blur variants, and desktop target applications."""
    home = Path.home()
    cfg = home / ".config"

    hypr_ver, variants = _detect_hyprland()
    supports_acrylic = "acrylic" in variants
    supports_kawase = "kawase" in variants

    rofi_bin = shutil.which("rofi") or ""
    rofi_ver = _run_cmd(["rofi", "-version"]).replace("Version:", "").strip() if rofi_bin else ""
    waybar_bin = shutil.which("waybar") or ""
    swaync_bin = shutil.which("swaync") or ""
    kitty_bin = shutil.which("kitty") or ""
    thunar_bin = shutil.which("thunar") or ""
    wlogout_bin = shutil.which("wlogout") or ""

    refraction_note = (
        "Uses Hyprland's global decoration.blur.variant (shared across all blurred surfaces)."
        if supports_acrylic
        else "Hyprland Acrylic variant not detected; falls back to Kawase blur."
    )

    targets: dict[str, DesktopTarget] = {
        "waybar": DesktopTarget(
            id="waybar",
            name="Waybar",
            category="Status Bar",
            binary=waybar_bin,
            installed=bool(waybar_bin and (cfg / "waybar/config.jsonc").exists()),
            version=_run_cmd(["waybar", "-v"]).splitlines()[-1].strip() if waybar_bin else "",
            config_files=[cfg / "waybar/colors.css", cfg / "waybar/style.css"],
            reload_method="Restart Waybar with GTK3_MODULES=libwaybar_pacman.so",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Hyprland global blur:variant and passes (shared across all blurred surfaces)",
                ],
                unsupported_notes={
                    "shadow": "Waybar layer shell shadows are disabled for clean floating pill edges; global compositor shadow affects windows only.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "rofi_launcher": DesktopTarget(
            id="rofi_launcher",
            name="Rofi App Launcher",
            category="Launcher",
            binary=rofi_bin,
            installed=bool(rofi_bin and (cfg / "rofi/applauncher/theme.rasi").exists()),
            version=rofi_ver,
            config_files=[
                cfg / "rofi/applauncher/assets/onedark.rasi",
                cfg / "rofi/applauncher/theme.rasi",
            ],
            reload_method="Applies immediately on next launcher invocation",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Shares Hyprland layer namespace '^rofi$' blur toggle with Emoji Picker, Clipboard, and Wallpaper Picker",
                    "Hyprland global blur:variant (shared across all blurred surfaces)",
                ],
                unsupported_notes={
                    "shadow": "Rofi widgets do not support CSS box-shadow.",
                    "border_opacity": "Rofi border-color applies uniformly to all 4 edges (uneven edge brightness approximated via background gradient).",
                    "refraction": refraction_note,
                },
            ),
        ),
        "rofi_emoji": DesktopTarget(
            id="rofi_emoji",
            name="Rofi Emoji Picker",
            category="Emoji Picker",
            binary=rofi_bin,
            installed=bool(rofi_bin and (cfg / "rofi/emoji/theme.rasi").exists()),
            version=rofi_ver,
            config_files=[
                cfg / "rofi/emoji/assets/onedark.rasi",
                cfg / "rofi/emoji/theme.rasi",
            ],
            reload_method="Applies immediately on next emoji picker invocation",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Shares Hyprland layer namespace '^rofi$' blur toggle with App Launcher, Clipboard, and Wallpaper Picker",
                    "Hyprland global blur:variant (shared across all blurred surfaces)",
                ],
                unsupported_notes={
                    "shadow": "Rofi widgets do not support CSS box-shadow.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "kitty": DesktopTarget(
            id="kitty",
            name="Kitty Terminal",
            category="Terminal",
            binary=kitty_bin,
            installed=bool(kitty_bin and (cfg / "kitty/kitty.conf").exists()),
            version=_run_cmd(["kitty", "--version"]).split()[1] if kitty_bin else "",
            config_files=[cfg / "kitty/kitty.conf", cfg / "kitty/theme-manager.conf"],
            reload_method="Live reload via SIGUSR1 + Hyprland window rule reload",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=False,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=True,
                supports_iridescent_edge=False,
                requires_reopen=False,
                shared_dependencies=[
                    "Uses Hyprland global blur:variant and decoration.shadow",
                ],
                unsupported_notes={
                    "gradient": "Kitty terminal does not support multi-stop CSS background gradients (approximated with solid tinted opacity).",
                    "iridescent_edge": "Hyprland window borders use a single active/inactive color unless overridden globally; Kitty uses accent border approximation.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "thunar": DesktopTarget(
            id="thunar",
            name="Thunar File Manager",
            category="File Manager",
            binary=thunar_bin,
            installed=bool(thunar_bin and (cfg / "gtk-3.0/gtk.css").exists()),
            version=(_run_cmd(["thunar", "--version"]).splitlines()[0].split()[1] if thunar_bin else ""),
            config_files=[cfg / "gtk-3.0/gtk.css", cfg / "gtk-3.0/theme-manager.css"],
            reload_method="Hyprland window rule updates live; running Thunar windows must be reopened for GTK3 CSS",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=True,
                supports_iridescent_edge=True,
                requires_reopen=True,
                shared_dependencies=[
                    "GTK3 theme-manager.css targets Thunar-specific selectors (.thunar) to avoid affecting unrelated GTK3 apps",
                    "Uses Hyprland global blur:variant and decoration.shadow",
                ],
                unsupported_notes={
                    "requires_reopen": "GTK3 does not hot-reload gtk.css into already-running Thunar processes; close and reopen Thunar windows.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "swaync": DesktopTarget(
            id="swaync",
            name="SwayNC Notifications",
            category="Notification Daemon",
            binary=swaync_bin,
            installed=bool(swaync_bin and (cfg / "swaync/style.css").exists()),
            version=_run_cmd(["swaync", "--version"]).split()[-1] if swaync_bin else "",
            config_files=[cfg / "swaync/colors.css", cfg / "swaync/style.css"],
            reload_method="Live CSS reload via swaync-client -rs",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Hyprland global blur:variant (shared across all blurred surfaces)",
                ],
                unsupported_notes={
                    "shadow": "Drop shadow omitted in GTK4 CSS to keep edges crisp without heavy GPU blur.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "wlogout": DesktopTarget(
            id="wlogout",
            name="wlogout Power Menu",
            category="Floating Panel",
            binary=wlogout_bin,
            installed=bool(wlogout_bin and (cfg / "wlogout/style.css").exists()),
            version="",
            config_files=[cfg / "wlogout/style.css"],
            reload_method="Applies immediately on next wlogout invocation",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Hyprland global blur:variant via layer namespace '^logout_dialog$'",
                ],
                unsupported_notes={
                    "refraction": refraction_note,
                },
            ),
        ),
        "rofi_cliphist": DesktopTarget(
            id="rofi_cliphist",
            name="Rofi Clipboard Menu",
            category="Floating Menu",
            binary=rofi_bin,
            installed=bool(rofi_bin and (cfg / "rofi/cliphist/theme.rasi").exists()),
            version=rofi_ver,
            config_files=[
                cfg / "rofi/cliphist/assets/onedark.rasi",
                cfg / "rofi/cliphist/theme.rasi",
            ],
            reload_method="Applies immediately on next clipboard menu invocation",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Shares Hyprland layer namespace '^rofi$' blur toggle with App Launcher, Emoji Picker, and Wallpaper Picker",
                ],
                unsupported_notes={
                    "shadow": "Rofi widgets do not support CSS box-shadow.",
                    "refraction": refraction_note,
                },
            ),
        ),
        "rofi_wallpaper": DesktopTarget(
            id="rofi_wallpaper",
            name="Rofi Wallpaper Picker",
            category="Floating Menu",
            binary=rofi_bin,
            installed=bool(rofi_bin and (cfg / "rofi/wallpaper-changer/theme.rasi").exists()),
            version=rofi_ver,
            config_files=[
                cfg / "rofi/wallpaper-changer/assets/onedark.rasi",
                cfg / "rofi/wallpaper-changer/theme.rasi",
            ],
            reload_method="Applies immediately on next wallpaper picker invocation",
            capabilities=TargetCapabilities(
                supports_opacity=True,
                supports_blur=True,
                supports_refraction=supports_acrylic,
                supports_gradient=True,
                supports_border_opacity=True,
                supports_corner_radius=True,
                supports_shadow=False,
                supports_iridescent_edge=True,
                requires_reopen=False,
                shared_dependencies=[
                    "Shares Hyprland layer namespace '^rofi$' blur toggle with App Launcher, Emoji Picker, and Clipboard",
                ],
                unsupported_notes={
                    "shadow": "Rofi widgets do not support CSS box-shadow.",
                    "refraction": refraction_note,
                },
            ),
        ),
    }

    wp_script = cfg / "hypr/scripts/wallpaper-theme.py"
    return SystemInfo(
        hyprland_version=hypr_ver,
        hyprland_config=cfg / "hypr/hyprland.lua",
        hyprland_syntax="Native Lua (hyprland.lua)",
        blur_variants=variants,
        supports_acrylic=supports_acrylic,
        supports_kawase=supports_kawase,
        gpu_summary=_detect_gpu(),
        ram_total_mb=_detect_ram_mb(),
        targets=targets,
        wallpaper_script=wp_script if wp_script.exists() else None,
    )
