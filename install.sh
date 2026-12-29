#!/usr/bin/env bash
# =============================================================================
#  Arch Linux + Hyprland Rice Installer (Laptop-Optimized)
# =============================================================================
#  Usage:
#    chmod +x install.sh
#    ./install.sh [--skip-packages] [--no-restart] [--dry-run]
# =============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR="$HOME/.config/rice-backup-$(date +%Y-%m-%d_%H%M%S)"
SKIP_PACKAGES=false
NO_RESTART=false
DRY_RUN=false

for arg in "$@"; do
    case "$arg" in
        --skip-packages) SKIP_PACKAGES=true ;;
        --no-restart)    NO_RESTART=true ;;
        --dry-run)       DRY_RUN=true ;;
        -h|--help)
            echo "Usage: $0 [--skip-packages] [--no-restart] [--dry-run]"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

run() {
    if [ "$DRY_RUN" = true ]; then
        echo "[dry-run] $*"
    else
        "$@"
    fi
}

echo "==> Arch + Hyprland Rice Installer"
echo "    Source: $REPO_DIR"
[ "$DRY_RUN" = true ] && echo "    Mode:   DRY RUN (no changes will be made)"

if [ "$SKIP_PACKAGES" = false ]; then
    if ! command -v pacman >/dev/null 2>&1; then
        echo "ERROR: pacman not found. This installer targets Arch Linux (or use --skip-packages)." >&2
        exit 1
    fi

    OFFICIAL_PKGS=(
        # Core Wayland / Hyprland stack
        hyprland xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
        waybar swaync hyprlock hypridle hyprsunset awww
        # Launcher, clipboard, screenshots & OCR
        rofi rofi-emoji cliphist wl-clipboard grim slurp tesseract tesseract-data-eng
        # Desktop apps & utilities
        kitty thunar firefox yazi fastfetch pavucontrol brightnessctl playerctl cava imagemagick
        networkmanager network-manager-applet blueman power-profiles-daemon ananicy-cpp
        pacman-contrib libnotify ffmpeg xfce-polkit
        # Theme & fonts
        adw-gtk-theme breeze-icons ttf-jetbrains-mono-nerd noto-fonts-cjk
        # Build & Python bindings for live Waybar Pac-Man GTK3 module
        gcc pkgconf gtk3 python python-gobject python-cairo gtk-layer-shell python-pillow python-requests
        # CLI quality-of-life tools
        eza bat ripgrep fd fzf zoxide delta zsh zsh-syntax-highlighting zsh-autosuggestions
    )

    echo "==> Installing official repository packages..."
    run sudo pacman -S --needed --noconfirm "${OFFICIAL_PKGS[@]}"

    # Optional AUR packages (wlogout, cachyos-ananicy-rules)
    if command -v paru >/dev/null 2>&1; then
        echo "==> Installing wlogout and cachyos-ananicy-rules via paru..."
        run paru -S --needed --noconfirm wlogout cachyos-ananicy-rules || echo "WARN: optional AUR install skipped/failed."
    elif command -v yay >/dev/null 2>&1; then
        echo "==> Installing wlogout and cachyos-ananicy-rules via yay..."
        run yay -S --needed --noconfirm wlogout cachyos-ananicy-rules || echo "WARN: optional AUR install skipped/failed."
    else
        echo "NOTE: No AUR helper (paru/yay) found. Install 'wlogout' and 'cachyos-ananicy-rules' manually if desired."
    fi

    # Enable ananicy-cpp automatic process priority tuning (does not touch /etc/ananicy.d overrides)
    if systemctl list-unit-files ananicy-cpp.service >/dev/null 2>&1; then
        echo "==> Enabling ananicy-cpp service..."
        run sudo systemctl enable --now ananicy-cpp || echo "WARN: could not enable ananicy-cpp."
    fi
fi

# Back up any existing config folders we are about to overwrite
echo "==> Backing up existing configs to: $BACKUP_DIR"
run mkdir -p "$BACKUP_DIR" "$HOME/.config" "$HOME/.local/bin" "$HOME/.local/share" "$HOME/Pictures/Screenshots" "$HOME/Pictures/wallpapers"

for item in hypr waybar rofi swaync kitty wlogout fastfetch gtk-3.0 gtk-4.0 cava clock-rs; do
    if [ -e "$HOME/.config/$item" ]; then
        run cp -a "$HOME/.config/$item" "$BACKUP_DIR/"
    fi
done

# Copy rice configs & bundled Theme Manager
echo "==> Deploying .config files..."
for d in hypr waybar rofi swaync kitty wlogout fastfetch gtk-3.0 gtk-4.0 cava clock-rs; do
    if [ -d "$REPO_DIR/.config/$d" ]; then
        run mkdir -p "$HOME/.config/$d"
        run cp -a "$REPO_DIR/.config/$d/." "$HOME/.config/$d/"
    fi
done

echo "==> Deploying Hypr Theme Manager..."
run rm -rf "$HOME/.local/share/hypr-theme-manager"
run cp -a "$REPO_DIR/.local/share/hypr-theme-manager" "$HOME/.local/share/"
run cp -a "$REPO_DIR/.local/bin/hypr-theme-manager" "$REPO_DIR/.local/bin/hypr-theme-popup" "$REPO_DIR/.local/bin/perf-mode" "$REPO_DIR/.local/bin/rofi-askpass" "$REPO_DIR/.local/bin/osd-notify" "$HOME/.local/bin/"

# Ensure scripts are executable
echo "==> Setting executable permissions..."
if [ "$DRY_RUN" = false ]; then
    chmod +x \
        "$HOME/.local/bin/hypr-theme-manager" \
        "$HOME/.local/bin/hypr-theme-popup" \
        "$HOME/.local/bin/perf-mode" \
        "$HOME/.local/bin/rofi-askpass" \
        "$HOME/.local/bin/osd-notify" \
        "$HOME/.config/hypr/scripts/"*.sh \
        "$HOME/.config/hypr/scripts/"*.py \
        "$HOME/.config/waybar/scripts/"*.sh \
        "$HOME/.config/waybar/scripts/"*.py \
        "$HOME/.config/rofi/"*/*.sh 2>/dev/null || true
fi

# Author's recommended Workspace 1 autostart prompt
if [ "$DRY_RUN" = false ] && [ -t 0 ]; then
    echo ""
    echo "==> Workspace 1 Autostart (Author's Recommended)"
    echo "    Launches: cava (wallpaper gradient) + clock-rs (adaptive color) + Aeri (ytm-rs)"
    read -r -p "    Keep this Workspace 1 autostart setup? [Y/n]: " ws1_reply
    case "${ws1_reply:-Y}" in
        [nN]|[nN][oO])
            cat > "$HOME/.config/hypr/scripts/ws1-autostart.sh" <<'EOF'
#!/usr/bin/env bash
# Classic Workspace 1 autostart (customized during install)
hyprctl eval 'hl.exec_cmd("kitty --single-instance", {workspace="1"})' >/dev/null 2>&1 || true
hyprctl eval 'hl.exec_cmd("firefox", {workspace="1"})' >/dev/null 2>&1 || true
hyprctl eval 'hl.exec_cmd("thunar", {workspace="1"})' >/dev/null 2>&1 || true
EOF
            chmod +x "$HOME/.config/hypr/scripts/ws1-autostart.sh"
            echo "    Switched Workspace 1 autostart to kitty + firefox + thunar."
            ;;
        *)
            echo "    Keeping author's recommended Workspace 1 autostart."
            if ! command -v clock-rs >/dev/null 2>&1 && [ ! -x "$HOME/.cargo/bin/clock-rs" ]; then
                echo "    Tip: install clock-rs with: cargo install clock-rs"
            fi
            if ! command -v ytm-rs >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/ytm-rs" ]; then
                echo "    Tip: install Aeri (ytm-rs) into ~/.local/bin/ytm-rs if you want the music pane."
            fi
            ;;
    esac
fi

# Compile the live GTK3 Waybar Pac-Man module
echo "==> Compiling libwaybar_pacman.so..."
if [ "$DRY_RUN" = false ]; then
    gcc -shared -fPIC -O2 \
        "$HOME/.config/waybar/scripts/waybar_pacman.c" \
        -o "$HOME/.config/waybar/scripts/libwaybar_pacman.so" \
        $(pkg-config --cflags --libs gtk+-3.0) -lm
else
    echo "[dry-run] gcc -shared -fPIC -O2 ~/.config/waybar/scripts/waybar_pacman.c -o ~/.config/waybar/scripts/libwaybar_pacman.so ..."
fi

# Configure GTK dark theme, icon/cursor hints & JetBrainsMono Nerd Font
if command -v gsettings >/dev/null 2>&1; then
    echo "==> Applying GTK dark theme and JetBrainsMono Nerd Font..."
    run gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' || true
    run gsettings set org.gnome.desktop.interface gtk-theme 'adw-gtk3-dark' || true
    run gsettings set org.gnome.desktop.interface font-name 'JetBrainsMono Nerd Font 11' || true
    run gsettings set org.gnome.desktop.interface monospace-font-name 'JetBrainsMono Nerd Font 11' || true
    run gsettings set org.gnome.desktop.wm.preferences button-layout ':' || true
fi

# Restart Hyprland & Waybar if currently inside a Hyprland session
if [ "$NO_RESTART" = false ] && [ "$DRY_RUN" = false ] && [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]; then
    echo "==> Reloading Hyprland and restarting Waybar..."
    hyprctl reload >/dev/null 2>&1 || true
    "$HOME/.config/waybar/scripts/session-waybar.sh" restart
    pgrep -x hypridle >/dev/null 2>&1 || (command -v hypridle >/dev/null 2>&1 && setsid -f hypridle >/dev/null 2>&1) || true
fi

echo ""
echo "============================================================================="
echo "  Installation complete!"
echo "============================================================================="
echo "  Backup saved:   $BACKUP_DIR"
echo "  Pac-Man config: ~/.config/waybar/pacman-last-stand.conf"
echo "  Keybinds help:  Press Super + K after logging into Hyprland"
echo "  Uninstall egg:  ~/.config/waybar/scripts/pacman-last-stand-uninstall.sh"
echo ""
echo "  Tip: Add your shell aliases & viins bindings to ~/.zshrc.local for"
echo "  eza (ls/ll/lt), bat (cat), zsh-syntax-highlighting, and Kitty word jumps."
echo "============================================================================="
