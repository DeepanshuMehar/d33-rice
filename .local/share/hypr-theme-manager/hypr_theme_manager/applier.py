"""Transactional validation, backup, atomic write, reload, and rollback engine."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .generators import PlannedWrite, build_plan
from .inspector import SystemInfo
from .models import ProfileStore, ThemeProfile


@dataclass
class ApplyResult:
    success: bool
    message: str
    affected_targets: list[str] = field(default_factory=list)
    reloaded: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    rolled_back: bool = False
    backup_dir: Path | None = None


def _backup_root() -> Path:
    root = Path.home() / ".local/share/hypr-theme-manager/backups"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _last_backup_pointer() -> Path:
    return Path.home() / ".local/share/hypr-theme-manager/last_backup.txt"


def has_previous_backup() -> bool:
    ptr = _last_backup_pointer()
    if not ptr.exists():
        return False
    bdir = Path(ptr.read_text(encoding="utf-8").strip())
    return (bdir / "manifest.json").exists()


def _validate_gtk_css(css_path: Path, gtk_version: str) -> list[str]:
    script = (
        "import sys, gi\n"
        f"gi.require_version('Gtk', '{gtk_version}')\n"
        "from gi.repository import Gtk\n"
        "errs = []\n"
        "p = Gtk.CssProvider()\n"
        "p.connect('parsing-error', lambda _p, sec, err: errs.append(f'line {sec.get_start_location().lines + 1}: {err.message}'))\n"
        "p.load_from_path(sys.argv[1])\n"
        "if errs:\n"
        "    print('\\n'.join(errs))\n"
        "    sys.exit(1)\n"
    )
    res = subprocess.run(
        ["python3", "-c", script, str(css_path)],
        text=True,
        capture_output=True,
        timeout=5,
    )
    if res.returncode != 0:
        detail = (res.stdout or res.stderr).strip()
        return [f"GTK{gtk_version} CSS validation failed ({css_path.name}): {detail}"]
    return []


def validate_plan(profile: ThemeProfile, sysinfo: SystemInfo, writes: list[PlannedWrite]) -> list[str]:
    """Validate profile settings and every generated configuration in an isolated temp stage."""
    errors = profile.validate()
    if errors:
        return errors

    with tempfile.TemporaryDirectory(prefix="htm-validate-") as tmp:
        stage = Path(tmp)
        staged_map: dict[Path, Path] = {}

        # Copy target sibling files first so @import / relative includes resolve cleanly
        for w in writes:
            rel = str(w.path).lstrip("/")
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if w.path.parent.exists():
                for sib in w.path.parent.iterdir():
                    if sib.is_file() and sib.suffix in (".css", ".rasi", ".conf", ".lua"):
                        s_dest = dest.parent / sib.name
                        if not s_dest.exists():
                            shutil.copy2(sib, s_dest)
                assets = w.path.parent / "assets"
                if assets.is_dir():
                    a_dest = dest.parent / "assets"
                    if not a_dest.exists():
                        shutil.copytree(assets, a_dest)
            dest.write_text(w.content, encoding="utf-8")
            staged_map[w.path] = dest

        for orig, staged in staged_map.items():
            s_str = str(orig)
            if orig.suffix == ".lua":
                if shutil.which("luac"):
                    res = subprocess.run(["luac", "-p", str(staged)], text=True, capture_output=True, timeout=5)
                    if res.returncode != 0:
                        errors.append(f"Lua syntax error in {orig.name}: {res.stderr.strip()}")
            elif s_str.endswith("swaync/style.css"):
                errors.extend(_validate_gtk_css(staged, "4.0"))
            elif s_str.endswith(("waybar/style.css", "gtk-3.0/theme-manager.css", "wlogout/style.css")):
                errors.extend(_validate_gtk_css(staged, "3.0"))
            elif orig.name == "theme.rasi" or (orig.parent.name == "assets" and orig.suffix == ".rasi"):
                # Validate via the parent theme.rasi if this is an assets/*.rasi write
                theme_rasi = staged if orig.name == "theme.rasi" else staged.parent.parent / "theme.rasi"
                if theme_rasi.exists() and shutil.which("rofi"):
                    res = subprocess.run(
                        ["rofi", "-dump-theme", "-theme", str(theme_rasi)],
                        text=True,
                        capture_output=True,
                        timeout=5,
                    )
                    if res.returncode != 0:
                        errors.append(f"Rofi theme validation failed ({theme_rasi.parent.name}): {res.stderr.strip()}")

    return errors


def _create_backup(paths: list[Path], state_file: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bdir = _backup_root() / f"{ts}-{os.getpid()}"
    files_dir = bdir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, object]] = []
    seen: set[Path] = set()
    all_paths = list(paths) + ([state_file] if state_file not in paths else [])

    for idx, p in enumerate(all_paths):
        if p in seen:
            continue
        seen.add(p)
        existed = p.exists()
        backup_rel = f"{idx}_{p.name}"
        if existed:
            shutil.copy2(p, files_dir / backup_rel)
        manifest.append({
            "original_path": str(p),
            "existed": existed,
            "backup_file": backup_rel if existed else None,
        })

    (bdir / "manifest.json").write_text(json.dumps({"entries": manifest}, indent=2) + "\n", encoding="utf-8")
    return bdir


def _restore_from_backup(bdir: Path) -> list[str]:
    errs: list[str] = []
    manifest = json.loads((bdir / "manifest.json").read_text(encoding="utf-8"))
    files_dir = bdir / "files"
    for entry in manifest.get("entries", []):
        orig = Path(entry["original_path"])
        existed = bool(entry["existed"])
        bname = entry.get("backup_file")
        try:
            if existed and bname:
                orig.parent.mkdir(parents=True, exist_ok=True)
                tmp = orig.with_name(f".{orig.name}.restore.tmp")
                shutil.copy2(files_dir / bname, tmp)
                tmp.replace(orig)
            elif not existed and orig.exists():
                orig.unlink()
        except Exception as exc:
            errs.append(f"Failed to restore {orig}: {exc}")
    return errs


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.htm.tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def _reload_components(affected: set[str], sysinfo: SystemInfo) -> tuple[list[str], list[str], list[str]]:
    reloaded: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    # 1. Hyprland
    if shutil.which("hyprctl") and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        res = subprocess.run(["hyprctl", "reload"], text=True, capture_output=True, timeout=5)
        if res.returncode != 0:
            errors.append(f"hyprctl reload failed: {res.stderr.strip() or res.stdout.strip()}")
        else:
            cfg_errs = subprocess.run(["hyprctl", "configerrors"], text=True, capture_output=True, timeout=5)
            err_txt = cfg_errs.stdout.strip()
            if err_txt:
                errors.append(f"Hyprland configerrors after reload: {err_txt}")
            else:
                reloaded.append("Hyprland")

    # 2. Waybar (preserve libwaybar_pacman.so)
    if "waybar" in affected:
        pacman_mod = Path.home() / ".config/waybar/scripts/libwaybar_pacman.so"
        was_running = subprocess.run(["pgrep", "-x", "waybar"], capture_output=True).returncode == 0
        if was_running:
            subprocess.run(["pkill", "-x", "waybar"], capture_output=True)
            time.sleep(0.25)
            env = os.environ.copy()
            if pacman_mod.exists():
                env["GTK3_MODULES"] = str(pacman_mod)
            subprocess.Popen(
                ["waybar"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            reloaded.append("Waybar (with libwaybar_pacman.so)")
        else:
            warnings.append("Waybar was not running; updated config will apply when started.")

    # 3. SwayNC
    if "swaync" in affected:
        if subprocess.run(["pgrep", "-x", "swaync"], capture_output=True).returncode == 0:
            res = subprocess.run(["swaync-client", "-rs"], text=True, capture_output=True, timeout=5)
            if res.returncode == 0:
                reloaded.append("SwayNC")
            else:
                errors.append(f"swaync-client -rs failed: {res.stderr.strip()}")
        else:
            warnings.append("SwayNC was not running; updated CSS will apply on next start.")

    # 4. Kitty
    if "kitty" in affected:
        if subprocess.run(["pgrep", "-x", "kitty"], capture_output=True).returncode == 0:
            subprocess.run(["pkill", "-SIGUSR1", "-x", "kitty"], capture_output=True)
            reloaded.append("Kitty (SIGUSR1)")

    # 5. Thunar reopen note
    if "thunar" in affected:
        if subprocess.run(["pgrep", "-x", "thunar"], capture_output=True).returncode == 0:
            warnings.append("Thunar is running: reopen Thunar windows to pick up updated GTK3 CSS.")

    # 6. On-demand launchers note
    if any(t in affected for t in ("rofi_launcher", "rofi_emoji", "rofi_cliphist", "rofi_wallpaper", "wlogout")):
        reloaded.append("On-demand menus (Rofi / wlogout apply on next launch)")

    return reloaded, warnings, errors


def apply_profile(
    profile: ThemeProfile,
    sysinfo: SystemInfo,
    store: ProfileStore,
    *,
    dry_run: bool = False,
    reload_live: bool = True,
    inject_failure: bool = False,
) -> ApplyResult:
    """Validate, back up, atomically write, and reload a profile with rollback on failure."""
    writes, plan_notes = build_plan(profile, sysinfo)
    val_errors = validate_plan(profile, sysinfo, writes)
    if val_errors:
        return ApplyResult(
            success=False,
            message="Validation failed before touching any files.",
            errors=val_errors,
        )

    affected_ids = [
        tid
        for tid, t in sysinfo.targets.items()
        if t.installed and profile.effective_style(tid) is not None
    ]
    if dry_run:
        return ApplyResult(
            success=True,
            message=f"Dry-run validation passed ({len(writes)} file(s) staged).",
            affected_targets=affected_ids,
            warnings=plan_notes,
        )

    bdir = _create_backup([w.path for w in writes], store.state_file)

    try:
        for idx, w in enumerate(writes):
            if inject_failure and idx == len(writes) - 1:
                raise RuntimeError("Injected transactional write failure for rollback verification.")
            _atomic_write(w.path, w.content)

        if reload_live:
            reloaded, reload_warnings, reload_errors = _reload_components(set(affected_ids), sysinfo)
        else:
            reloaded, reload_warnings, reload_errors = [], [], []

        if reload_errors:
            raise RuntimeError("; ".join(reload_errors))

        store.save_active_state(profile, affected_ids)
        _last_backup_pointer().parent.mkdir(parents=True, exist_ok=True)
        _last_backup_pointer().write_text(str(bdir), encoding="utf-8")

        return ApplyResult(
            success=True,
            message=f"Applied '{profile.name}' across {len(affected_ids)} target(s).",
            affected_targets=affected_ids,
            reloaded=reloaded,
            warnings=plan_notes + reload_warnings,
            backup_dir=bdir,
        )
    except Exception as exc:
        rb_errs = _restore_from_backup(bdir)
        if reload_live:
            _reload_components(set(affected_ids), sysinfo)
        return ApplyResult(
            success=False,
            message=f"Apply failed and rolled back to previous settings: {exc}",
            affected_targets=affected_ids,
            errors=[str(exc)] + rb_errs,
            rolled_back=True,
            backup_dir=bdir,
        )


def restore_previous_theme(sysinfo: SystemInfo, store: ProfileStore, reload_live: bool = True) -> ApplyResult:
    """Restore files from the most recent backup created prior to the last Apply Theme."""
    ptr = _last_backup_pointer()
    if not ptr.exists():
        return ApplyResult(success=False, message="No previous theme backup found.")
    bdir = Path(ptr.read_text(encoding="utf-8").strip())
    if not (bdir / "manifest.json").exists():
        return ApplyResult(success=False, message="Backup manifest is missing.")

    rb_errs = _restore_from_backup(bdir)
    if rb_errs:
        return ApplyResult(success=False, message="Restore completed with errors.", errors=rb_errs)

    all_ids = {tid for tid, t in sysinfo.targets.items() if t.installed}
    if reload_live:
        reloaded, warnings, reload_errors = _reload_components(all_ids, sysinfo)
    else:
        reloaded, warnings, reload_errors = [], [], []

    if reload_errors:
        return ApplyResult(
            success=False,
            message="Files restored, but live reload reported issues.",
            reloaded=reloaded,
            warnings=warnings,
            errors=reload_errors,
            backup_dir=bdir,
        )

    return ApplyResult(
        success=True,
        message="Previous theme restored cleanly.",
        affected_targets=sorted(all_ids),
        reloaded=reloaded,
        warnings=warnings,
        backup_dir=bdir,
    )
