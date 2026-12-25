"""Versioned data models, presets, and profile persistence for Hypr Theme Manager."""

from __future__ import annotations

import copy
import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"

PRESET_IDS = [
    "flat_transparency",
    "tinted_glass",
    "clear_glass",
    "liquid_glass",
    "liquid_glass_gradient",
    "iridescent_glass",
]

PRESET_META: dict[str, dict[str, str]] = {
    "flat_transparency": {
        "name": "Flat Transparency",
        "tagline": "Uniform translucent surfaces, crisp backdrop, no blur by default",
    },
    "tinted_glass": {
        "name": "Tinted Glass",
        "tagline": "Restrained tinted glass with soft diffusion and clean edges",
    },
    "clear_glass": {
        "name": "Clear Glass",
        "tagline": "High transparency with delicate edge highlights and optional refraction",
    },
    "liquid_glass": {
        "name": "Liquid Glass",
        "tagline": "Subtle background diffusion, curved optical edges and directional light",
    },
    "liquid_glass_gradient": {
        "name": "Liquid Glass + Gradient",
        "tagline": "Liquid Glass paired with a restrained multi-stop static gradient",
    },
    "iridescent_glass": {
        "name": "Iridescent Glass",
        "tagline": "Lightly diffused glass with subtle cyan, violet, or amber edge accents",
    },
}

IRIDESCENT_PALETTES: dict[str, tuple[str, str, str]] = {
    "cyan_violet": ("#5eead4", "#a78bfa", "#38bdf8"),
    "violet_amber": ("#a78bfa", "#fbbf24", "#60a5fa"),
    "cyan_amber": ("#2dd4bf", "#f59e0b", "#818cf8"),
}

GRADIENT_DIRECTIONS = ["135deg", "180deg", "90deg", "45deg"]

TARGET_MODES = ["follow_global", "custom", "keep_existing"]

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def normalize_hex(value: str, fallback: str = "#141822") -> str:
    if isinstance(value, str):
        v = value.strip()
        if not v.startswith("#"):
            v = "#" + v
        if HEX_RE.match(v):
            return v.lower()
    return fallback


@dataclass
class ThemeStyleSettings:
    """Visual and optical parameters for a global or per-application theme."""

    preset: str = "liquid_glass"
    tint_color: str = "#10141a"
    background_opacity: float = 0.26
    blur_strength: float = 0.45
    border_opacity: float = 0.20
    corner_radius: int = 16
    shadow_strength: float = 0.24
    accent_color: str = "#689cff"
    gradient_stops: list[str] = field(default_factory=lambda: ["#1b263b", "#261f38"])
    gradient_direction: str = "135deg"
    iridescent_palette: str = "cyan_violet"
    lightweight_mode: bool = False

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.preset not in PRESET_IDS:
            errors.append(f"Unknown preset '{self.preset}'.")
        if not HEX_RE.match(self.tint_color):
            errors.append(f"Invalid tint_color '{self.tint_color}'.")
        if not HEX_RE.match(self.accent_color):
            errors.append(f"Invalid accent_color '{self.accent_color}'.")
        if not (0.05 <= self.background_opacity <= 0.96):
            errors.append("background_opacity must be between 0.05 and 0.96.")
        if not (0.0 <= self.blur_strength <= 1.0):
            errors.append("blur_strength must be between 0.0 and 1.0.")
        if not (0.0 <= self.border_opacity <= 0.85):
            errors.append("border_opacity must be between 0.0 and 0.85.")
        if not (0 <= self.corner_radius <= 24):
            errors.append("corner_radius must be between 0 and 24.")
        if not (0.0 <= self.shadow_strength <= 1.0):
            errors.append("shadow_strength must be between 0.0 and 1.0.")
        if len(self.gradient_stops) not in (2, 3):
            errors.append("gradient_stops must contain 2 or 3 hex colors.")
        else:
            for s in self.gradient_stops:
                if not HEX_RE.match(s):
                    errors.append(f"Invalid gradient stop '{s}'.")
        if self.gradient_direction not in GRADIENT_DIRECTIONS:
            errors.append(f"Invalid gradient_direction '{self.gradient_direction}'.")
        if self.iridescent_palette not in IRIDESCENT_PALETTES:
            errors.append(f"Invalid iridescent_palette '{self.iridescent_palette}'.")
        return errors

    def sanitize(self) -> "ThemeStyleSettings":
        preset = self.preset if self.preset in PRESET_IDS else "liquid_glass"
        stops = [normalize_hex(s, "#1b263b") for s in (self.gradient_stops or [])][:3]
        while len(stops) < 2:
            stops.append("#261f38" if len(stops) == 1 else "#1b263b")
        return ThemeStyleSettings(
            preset=preset,
            tint_color=normalize_hex(self.tint_color, "#10141a"),
            background_opacity=round(clamp(self.background_opacity, 0.05, 0.96), 2),
            blur_strength=round(clamp(self.blur_strength, 0.0, 1.0), 2),
            border_opacity=round(clamp(self.border_opacity, 0.0, 0.85), 2),
            corner_radius=int(clamp(self.corner_radius, 0, 24)),
            shadow_strength=round(clamp(self.shadow_strength, 0.0, 1.0), 2),
            accent_color=normalize_hex(self.accent_color, "#689cff"),
            gradient_stops=stops,
            gradient_direction=self.gradient_direction if self.gradient_direction in GRADIENT_DIRECTIONS else "135deg",
            iridescent_palette=self.iridescent_palette if self.iridescent_palette in IRIDESCENT_PALETTES else "cyan_violet",
            lightweight_mode=bool(self.lightweight_mode),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ThemeStyleSettings":
        return cls(
            preset=str(data.get("preset", "liquid_glass")),
            tint_color=str(data.get("tint_color", "#10141a")),
            background_opacity=float(data.get("background_opacity", 0.26)),
            blur_strength=float(data.get("blur_strength", 0.45)),
            border_opacity=float(data.get("border_opacity", 0.20)),
            corner_radius=int(data.get("corner_radius", 16)),
            shadow_strength=float(data.get("shadow_strength", 0.24)),
            accent_color=str(data.get("accent_color", "#689cff")),
            gradient_stops=list(data.get("gradient_stops", ["#1b263b", "#261f38"])),
            gradient_direction=str(data.get("gradient_direction", "135deg")),
            iridescent_palette=str(data.get("iridescent_palette", "cyan_violet")),
            lightweight_mode=bool(data.get("lightweight_mode", False)),
        ).sanitize()


def preset_defaults(preset_id: str) -> ThemeStyleSettings:
    """Return calibrated default parameters for one of the 6 theme presets."""
    table = {
        "flat_transparency": ThemeStyleSettings(
            preset="flat_transparency",
            tint_color="#121418",
            background_opacity=0.72,
            blur_strength=0.0,
            border_opacity=0.14,
            corner_radius=12,
            shadow_strength=0.18,
            accent_color="#7aa2f7",
        ),
        "tinted_glass": ThemeStyleSettings(
            preset="tinted_glass",
            tint_color="#161b26",
            background_opacity=0.56,
            blur_strength=0.32,
            border_opacity=0.18,
            corner_radius=14,
            shadow_strength=0.24,
            accent_color="#689cff",
        ),
        "clear_glass": ThemeStyleSettings(
            preset="clear_glass",
            tint_color="#141820",
            background_opacity=0.20,
            blur_strength=0.38,
            border_opacity=0.24,
            corner_radius=16,
            shadow_strength=0.20,
            accent_color="#8ab4f8",
        ),
        "liquid_glass": ThemeStyleSettings(
            preset="liquid_glass",
            tint_color="#0e1014",
            background_opacity=0.25,
            blur_strength=0.45,
            border_opacity=0.20,
            corner_radius=16,
            shadow_strength=0.24,
            accent_color="#78aaff",
        ),
        "liquid_glass_gradient": ThemeStyleSettings(
            preset="liquid_glass_gradient",
            tint_color="#121622",
            background_opacity=0.30,
            blur_strength=0.48,
            border_opacity=0.22,
            corner_radius=16,
            shadow_strength=0.26,
            accent_color="#7aa2f7",
            gradient_stops=["#1a253d", "#241d38", "#162836"],
            gradient_direction="135deg",
        ),
        "iridescent_glass": ThemeStyleSettings(
            preset="iridescent_glass",
            tint_color="#121520",
            background_opacity=0.26,
            blur_strength=0.42,
            border_opacity=0.34,
            corner_radius=16,
            shadow_strength=0.24,
            accent_color="#5eead4",
            iridescent_palette="cyan_violet",
        ),
    }
    return copy.deepcopy(table.get(preset_id, table["liquid_glass"]))


@dataclass
class TargetConfig:
    """Per-application theme selection."""

    mode: str = "follow_global"
    style: ThemeStyleSettings = field(default_factory=lambda: preset_defaults("liquid_glass"))

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.mode not in TARGET_MODES:
            errors.append(f"Invalid target mode '{self.mode}'.")
        if self.mode == "custom":
            errors.extend(self.style.validate())
        return errors

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TargetConfig":
        mode = str(data.get("mode", "follow_global"))
        if mode not in TARGET_MODES:
            mode = "follow_global"
        style = ThemeStyleSettings.from_dict(data.get("style", {}))
        return cls(mode=mode, style=style)


@dataclass
class ThemeProfile:
    """Versioned full-desktop theme profile."""

    schema_version: str = SCHEMA_VERSION
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "Default Optical Glass"
    description: str = "Balanced minimal charcoal glass profile"
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    adaptive_wallpaper_tint: bool = False
    global_style: ThemeStyleSettings = field(default_factory=lambda: preset_defaults("liquid_glass"))
    targets: dict[str, TargetConfig] = field(default_factory=dict)

    def effective_style(self, target_id: str) -> ThemeStyleSettings | None:
        if target_id == "kitty":
            return None
        cfg = self.targets.get(target_id)
        if cfg is None or cfg.mode == "follow_global":
            return self.global_style
        if cfg.mode == "keep_existing":
            return None
        return cfg.style

    def clone(self, new_name: str | None = None, new_id: bool = False) -> "ThemeProfile":
        copied = copy.deepcopy(self)
        if new_name is not None:
            copied.name = new_name
        if new_id:
            copied.id = str(uuid.uuid4())[:8]
        copied.updated_at = datetime.now(timezone.utc).isoformat()
        return copied

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.schema_version.startswith("1."):
            errors.append(f"Unsupported profile schema_version '{self.schema_version}'.")
        if not self.name.strip():
            errors.append("Profile name cannot be empty.")
        errors.extend(self.global_style.validate())
        for tid, tcfg in self.targets.items():
            for err in tcfg.validate():
                errors.append(f"[{tid}] {err}")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "updated_at": self.updated_at,
            "adaptive_wallpaper_tint": self.adaptive_wallpaper_tint,
            "global_style": asdict(self.global_style),
            "targets": {k: asdict(v) for k, v in self.targets.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ThemeProfile":
        targets = {
            k: TargetConfig.from_dict(v)
            for k, v in (data.get("targets") or {}).items()
            if isinstance(v, dict)
        }
        return cls(
            schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
            id=str(data.get("id", str(uuid.uuid4())[:8])),
            name=str(data.get("name", "Imported Profile")),
            description=str(data.get("description", "")),
            updated_at=str(data.get("updated_at", datetime.now(timezone.utc).isoformat())),
            adaptive_wallpaper_tint=bool(data.get("adaptive_wallpaper_tint", False)),
            global_style=ThemeStyleSettings.from_dict(data.get("global_style", {})),
            targets=targets,
        )


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-")
    return s or "profile"


class ProfileStore:
    """Manages persistent saved profiles and active state in ~/.config/hypr-theme-manager/."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or (Path.home() / ".config" / "hypr-theme-manager")
        self.profiles_dir = self.base_dir / "profiles"
        self.state_file = self.base_dir / "state.json"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)

    def ensure_seed_profiles(self, detected_target_ids: list[str]) -> None:
        if list(self.profiles_dir.glob("*.json")):
            return
        seeds = [
            ThemeProfile(
                id="minimal-liquid-glass",
                name="Minimal Liquid Glass",
                description="Clean charcoal optical glass with subtle edge refraction",
                global_style=preset_defaults("liquid_glass"),
                targets={tid: TargetConfig(mode="follow_global") for tid in detected_target_ids},
            ),
            ThemeProfile(
                id="flat-battery-saver",
                name="Flat Transparency (Battery Saver)",
                description="Zero blur overhead for maximum Intel UHD battery life",
                global_style=preset_defaults("flat_transparency"),
                targets={tid: TargetConfig(mode="follow_global") for tid in detected_target_ids},
            ),
            ThemeProfile(
                id="mixed-optical-showcase",
                name="Mixed Optical Showcase",
                description="Per-app showcase: Gradient Waybar, Tinted Rofi, Iridescent Emoji, Flat Kitty, Clear Thunar",
                global_style=preset_defaults("liquid_glass"),
                targets={
                    "waybar": TargetConfig(mode="custom", style=preset_defaults("liquid_glass_gradient")),
                    "rofi_launcher": TargetConfig(mode="custom", style=preset_defaults("tinted_glass")),
                    "rofi_emoji": TargetConfig(mode="custom", style=preset_defaults("iridescent_glass")),
                    "kitty": TargetConfig(mode="keep_existing"),
                    "thunar": TargetConfig(mode="custom", style=preset_defaults("clear_glass")),
                    "swaync": TargetConfig(mode="follow_global"),
                },
            ),
        ]
        for p in seeds:
            self.save_profile(p)

    def list_profiles(self) -> list[ThemeProfile]:
        profiles: list[ThemeProfile] = []
        for path in sorted(self.profiles_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                profiles.append(ThemeProfile.from_dict(data))
            except Exception:
                continue
        return profiles

    def save_profile(self, profile: ThemeProfile) -> Path:
        profile.updated_at = datetime.now(timezone.utc).isoformat()
        path = self.profiles_dir / f"{profile.id}.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(profile.to_dict(), indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        return path

    def delete_profile(self, profile_id: str) -> None:
        path = self.profiles_dir / f"{profile_id}.json"
        if path.exists():
            path.unlink()

    def export_profile(self, profile: ThemeProfile, dest: Path) -> None:
        dest.write_text(json.dumps(profile.to_dict(), indent=2) + "\n", encoding="utf-8")

    def import_profile(self, src: Path) -> ThemeProfile:
        data = json.loads(src.read_text(encoding="utf-8"))
        profile = ThemeProfile.from_dict(data)
        errs = profile.validate()
        if errs:
            raise ValueError("; ".join(errs))
        existing_ids = {p.id for p in self.list_profiles()}
        if profile.id in existing_ids:
            profile.id = f"{slugify(profile.name)}-{str(uuid.uuid4())[:4]}"
        self.save_profile(profile)
        return profile

    def load_active_profile(self, detected_target_ids: list[str]) -> ThemeProfile:
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                if "active_profile" in data:
                    prof = ThemeProfile.from_dict(data["active_profile"])
                    for tid in detected_target_ids:
                        prof.targets.setdefault(tid, TargetConfig(mode="follow_global"))
                    return prof
            except Exception:
                pass
        return ThemeProfile(
            id="active-session",
            name="Current Desktop Theme",
            description="Active configuration",
            global_style=preset_defaults("liquid_glass"),
            targets={tid: TargetConfig(mode="follow_global") for tid in detected_target_ids},
        )

    def save_active_state(self, profile: ThemeProfile, managed_targets: list[str]) -> None:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "managed_targets": managed_targets,
            "adaptive_wallpaper_tint": profile.adaptive_wallpaper_tint,
            "active_profile": profile.to_dict(),
        }
        tmp = self.state_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.state_file)
