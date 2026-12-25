"""CLI and GTK4 GUI entry point for Hypr Theme Manager."""

from __future__ import annotations

import argparse
import sys

from .applier import apply_profile, restore_previous_theme
from .inspector import inspect_system
from .models import PRESET_IDS, PRESET_META, ProfileStore, TargetConfig, preset_defaults


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hypr Theme Manager — Arch + Hyprland Optical Theme Studio")
    parser.add_argument("--inspect", action="store_true", help="Print detected Hyprland & target capabilities and exit")
    parser.add_argument("--apply-preset", metavar="PRESET", choices=PRESET_IDS, help="Apply one of the 6 theme presets")
    parser.add_argument("--apply-profile", metavar="ID", help="Apply a saved profile by ID")
    parser.add_argument("--dry-run", action="store_true", help="Validate without modifying system files (with --apply-profile / --apply-preset)")
    parser.add_argument("--restore", action="store_true", help="Restore the previous theme backup")
    args = parser.parse_args(argv)

    if args.inspect:
        info = inspect_system()
        print(f"Hyprland: {info.hyprland_version} ({info.hyprland_syntax})")
        print(f"Blur variants: {info.blur_variants}")
        print(f"RAM: {info.ram_total_mb} MB | GPU: {info.gpu_summary}")
        for tid, t in info.targets.items():
            print(f"  - {tid}: installed={t.installed} ({t.name} {t.version})")
        return 0

    if args.restore:
        info = inspect_system()
        store = ProfileStore()
        res = restore_previous_theme(info, store)
        print(res.message)
        return 0 if res.success else 1

    if args.apply_preset:
        info = inspect_system()
        store = ProfileStore()
        installed_ids = [tid for tid, t in info.targets.items() if t.installed]
        prof = store.load_active_profile(installed_ids)
        lw = prof.global_style.lightweight_mode
        prof.id = f"preset-{args.apply_preset}"
        prof.name = PRESET_META[args.apply_preset]["name"]
        prof.description = PRESET_META[args.apply_preset]["tagline"]
        prof.global_style = preset_defaults(args.apply_preset)
        prof.global_style.lightweight_mode = lw
        for tid in installed_ids:
            if tid == "kitty":
                prof.targets[tid] = TargetConfig(mode="keep_existing")
                continue
            existing = prof.targets.get(tid)
            if existing and existing.mode == "keep_existing":
                continue
            prof.targets[tid] = TargetConfig(mode="follow_global")
        res = apply_profile(prof, info, store, dry_run=args.dry_run)
        print(res.message)
        for e in res.errors:
            print("ERROR:", e, file=sys.stderr)
        return 0 if res.success else 1

    if args.apply_profile:
        info = inspect_system()
        store = ProfileStore()
        matches = [p for p in store.list_profiles() if p.id == args.apply_profile]
        if not matches:
            print(f"Profile '{args.apply_profile}' not found.", file=sys.stderr)
            return 1
        res = apply_profile(matches[0], info, store, dry_run=args.dry_run)
        print(res.message)
        for e in res.errors:
            print("ERROR:", e, file=sys.stderr)
        return 0 if res.success else 1

    from .ui import HyprThemeManagerApp

    app = HyprThemeManagerApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
