# d33-rice — Arch Linux + Hyprland Rice (Laptop Edition)

A clean, lightweight, portable **Hyprland v0.55+ Lua** desktop setup built for laptops with integrated graphics. No Electron bars, no heavy background scripts, no hardcoded usernames—just crisp liquid-glass Waybar pills, adaptive wallpaper theming, a frosted-glass Rofi suite, a built-in Theme Manager, and a live GTK3 **Pac-Man "The Last Stand"** Waybar Easter egg.

---

## Screenshots

| Workspace 1 | Blank Workspace |
| :---: | :---: |
| ![Workspace 1](screenshots/workspace1.png) | ![Blank Workspace](screenshots/blank-workspace.png) |

| Kitty on Workspace 6 (`fastfetch`) |
| :---: |
| ![Kitty Workspace 6](screenshots/kitty-workspace6.png) |

### Live Preview (`Workspace 1`)
![Workspace 1 Live Preview](screenshots/workspace1-50fps.gif)

*(Full 60 FPS video: [workspace1-60fps.mp4](screenshots/workspace1-60fps.mp4))*

### Waybar Close-Up
![Waybar](screenshots/waybar.png)

---

## Measured Resource Usage (Real Hardware)

Tested on **Dell Latitude 3410** (`Intel Core i5-10310U`, Intel UHD `i915`, `7.5 GiB` RAM, `1920×1080` at `1.2×` scale, **Hyprland 0.57.2** / **Waybar v0.16.0**):

| Component | Live RAM (RSS) | Notes |
| :--- | ---: | :--- |
| `Hyprland` | `88.5 MB` | Wayland compositor (Lua config) |
| `swaync` | `69.2 MB` | Notifications & quick control center |
| `waybar` | `45.7 MB` | Status bar + live `libwaybar_pacman.so` module (`0%` idle animation CPU) |
| `hyprsunset` | `5.3 MB` | Hardware-level color temperature toggle |
| `awww-daemon` | `2.0 MB` | Lightweight Wayland wallpaper daemon |
| **Core Desktop Total** | **`~210.7 MB`** | *(Optional: `warp-taskbar` adds `98.7 MB` if Cloudflare WARP is used)* |

---

## Why It's Recommended for Laptops

- **Low memory footprint (`~211 MB` core):** Leaves almost all RAM free on `8 GB` laptops.
- **Built for integrated graphics (`i915`):** Avoids expensive real-time shaders and disables blur on large app windows (`no_blur = true` for `.*`, enabled only on lightweight UI layers).
- **Power-profile toggle on Battery icon:** Click Waybar's battery percentage to cycle *Power Saver → Balanced → Performance* via `power-profiles-daemon`.
- **Automatic idle management (`hypridle`):** Dims screen at `12 min`, locks with `hyprlock` at `15 min`, DPMS off at `17 min`, suspends at `30 min`.
- **Night light with temp cycle:** Left-click the Waybar moon/sun icon to toggle `hyprsunset`; right-click to cycle **`6500K → 4800K → 3800K`**.
- **CPU temperature right next to usage:** Reads `x86_pkg_temp` directly from `/sys/class/thermal/` (`70°C   34%`) with zero `lm_sensors` polling overhead.

---

## Highlights & Features

- **Spinning 2px Liquid-Glass Waybar:** 3 floating pills with native GTK3 CSS `@keyframes glass-border-spin` subtle sheen, workspace app icons, centered MPRIS media player, system tray (`show-passive-items: true`), Wi-Fi & Bluetooth popups, and crisp vector Pac-Man icon.
- **Dynamic Wallpaper Theming:** Changing wallpapers (`Super + W` or `Super + Shift + W`) automatically extracts an accent color for Hyprland's active window border and switches Waybar text contrast between black/white for bright/dark wallpapers.
- **Interactive Rofi Suite:** App launcher (`Super + D`), emoji picker (`Super + G`), image-preview clipboard history (`Super + Ctrl/Alt + V`), wallpaper picker (`Super + W`), compact Wi-Fi popup (rescan, connect, password prompt, Edit Connections), Theme Switcher (`Super + Shift + T`), and searchable Keybinds Cheatsheet (`Super + K`).
- **Clean Screenshot & OCR Wrapper:** `grim` + `slurp` with high-contrast gold selection box, live pixel dimensions, instant layer cleanup (no stuck overlays!), and `tesseract` text extraction (`Super + T`).
- **Hypr Theme Manager (bundled):** Full GUI (`Super + Alt + T`) and quick Rofi popup (`Super + Shift + T`) to manage profiles and presets across Hyprland, Waybar, Rofi, SwayNC, and `wlogout`.
- **Pac-Man — *THE LAST STAND* Easter Egg:** Click the yellow vector Pac-Man on the left of Waybar to trigger a real-time 60 FPS animation interacting directly with live Waybar widgets via `libwaybar_pacman.so` (zero screenshots, zero restarts, progressive real background transparency clip, panic & escape, elliptical orbital capture, gravitational suction at 70% width, stationary Final Boss power button aura counterattack, snappy dash lunge, boundary-clipped screen wrap, spring pop-in restore, `Escape` to cancel, retro munch sound at 20% volume).
  - Customize anytime in `~/.config/waybar/pacman-last-stand.conf`.
- **Unified Font & Dark Mode:** `JetBrainsMono Nerd Font` across Kitty, Waybar, Rofi, Hyprlock, and GTK3/4 (`adw-gtk3-dark`).

---

## Recommended Applications Used in This Rice

| Category | App | Why it fits this rice |
| :--- | :--- | :--- |
| **Terminal** | `kitty` | GPU-accelerated, crisp ligatures & font rendering, notepad-style `Ctrl+Left/Right/Backspace/C/V` shortcuts |
| **File Manager (GUI)** | `thunar` | Fast, lightweight GTK3 file manager; integrates cleanly with `adw-gtk3-dark` |
| **File Manager (TUI)** | `yazi` | Async Rust terminal file manager with fast previews |
| **Browser** | `firefox` | Reliable Wayland support; launched on Workspace 1 at login |
| **Status Bar** | `waybar` | Lightweight GTK3 bar extended with our live `libwaybar_pacman.so` module |
| **Launcher / Menus** | `rofi` | Single lightweight binary powering app launcher, Wi-Fi, clipboard, emoji, wallpaper, theme & keybind popups |
| **Notifications** | `swaync` | Compact notification daemon + quick toggles (volume, brightness, DND, MPRIS) |
| **Power Menu** | `wlogout` | Minimal Wayland logout overlay with toggleable keybind (`pkill -x wlogout \|\| wlogout`) |
| **Wallpaper Daemon** | `awww` | Lightweight (~2 MB RSS) animated wallpaper switcher |
| **Screenshots & OCR** | `grim` + `slurp` + `tesseract` | Minimal, fast region capture and offline text extraction with zero lingering freeze overlays |
| **System Info** | `fastfetch` | Near-instant C system info card replacing slower shell-based fetchers |
| **CLI Upgrades** | `eza`, `bat`, `ripgrep`, `fd`, `fzf`, `zoxide`, `delta` | Faster, icon-rich, syntax-highlighted replacements for `ls`, `cat`, `grep`, `find`, and `cd` |

---

## Keybinds (`Super + K` opens searchable popup)

| Keybind | Action |
| :--- | :--- |
| `Super + Return` | Terminal (`kitty`) |
| `Super + E` | File Manager (`thunar`) |
| `Super + B` | Browser (`firefox`) |
| `Super + D` | App Launcher (`rofi`) |
| `Super + K` | Keybinds Cheatsheet Popup |
| `Super + Shift + T` / `Super + Alt + T` | Theme Switcher Popup / Theme Manager GUI |
| `Super + W` / `Super + Shift + W` | Wallpaper Picker / Random Wallpaper |
| `Super + G` | Emoji Picker (`rofi`) |
| `Super + Ctrl + V` / `Super + Alt + V` | Clipboard History (`cliphist`) |
| `Super + N` | Notification Center (`swaync`) |
| `Super + Q` / `Super + C` | Close Active Window |
| `Super + F` | Toggle Fullscreen |
| `Super + V` / `Super + Shift + Space` | Toggle Floating |
| `Super + J` | Toggle Split (`dwindle`) |
| `Super + P` | Pseudotile |
| `Super + Arrows` / `Shift + Arrows` / `Alt + HJKL` | Focus / Resize / Swap |
| `Super + 1–0` / `Shift + 1–0` | Switch / Move to Workspace |
| `Super + S` / `Super + Alt + S` | Toggle / Move to Scratchpad |
| `Print` / `Super + Shift + S` | Region Screenshot (clipboard) |
| `Super + Print` | Fullscreen Screenshot (save + copy) |
| `Super + T` | OCR Text Extractor (clipboard) |
| `Super + X` / `Super + Shift + E` | Toggle Power Menu (`wlogout`) |
| `Super + Alt + L` | Lock Screen (`hyprlock`) |
| `Super + Alt + R` | Reload Waybar & SwayNC |
| `Super + Ctrl + B` | Toggle Waybar Visibility |
| `Super + M` | Exit Hyprland |

---

## Installation (Arch Linux)

```bash
git clone https://github.com/DeepanshuMehar/d33-rice.git
cd d33-rice
chmod +x install.sh
./install.sh
```

**Installer flags:**
- `--dry-run` — preview actions without modifying files or installing packages.
- `--skip-packages` — deploy dotfiles and compile `libwaybar_pacman.so` only.
- `--no-restart` — skip reloading Hyprland / restarting Waybar at the end.

After installing, **log out and select Hyprland** from your display manager (e.g., SDDM).

### Rollback / Uninstall
- Your previous `~/.config` folders are automatically backed up to `~/.config/rice-backup-<timestamp>/`.
- To remove only the Pac-Man Easter egg:
  ```bash
  ~/.config/waybar/scripts/pacman-last-stand-uninstall.sh
  ```

---

## Repository Structure

```text
.
├── .config/
│   ├── fastfetch/          # Minimal yellow-accent system info card
│   ├── gtk-3.0/ & gtk-4.0/ # adw-gtk3-dark + JetBrainsMono Nerd Font
│   ├── hypr/               # hyprland.lua, hyprlock, hypridle, scripts
│   ├── kitty/              # Terminal config + notepad-style bindings
│   ├── rofi/               # Launcher, emoji, cliphist, wallpaper & theme popup
│   ├── swaync/             # Notification center (20% volume)
│   ├── waybar/             # 3-pill liquid-glass bar, Wi-Fi, night mode, Pac-Man module
│   └── wlogout/            # Toggleable power menu (relative icon paths)
├── .local/
│   ├── bin/                # hypr-theme-manager & hypr-theme-popup launchers
│   └── share/hypr-theme-manager/
├── screenshots/            # Drop showcase screenshots here
├── install.sh              # Portable Arch installer + C module builder
├── .gitignore
└── README.md
```
