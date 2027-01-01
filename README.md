# d33-rice

A Lua-based Hyprland setup for Arch Linux laptops with integrated graphics. Three floating Waybar panels adapt to your wallpaper, and a built-in Theme Manager keeps the desktop, menus and notifications in sync.

[Install](#installation) · [Shortcuts](#shortcuts) · [Laptop controls](#laptop-controls) · [Memory usage](#memory-usage) · [Restore configs](#restore-configs)

![Workspace 1 with the three floating Waybar panels](screenshots/workspace1-50fps.gif)

[Watch the desktop demo (60 FPS)](screenshots/workspace1-60fps.mp4) · [View the still screenshot](screenshots/workspace1.png)

![Waybar close-up showing workspaces, media controls and system indicators](screenshots/waybar.png)

**Try the yellow icon.** Click Pac-Man on the left of Waybar to start *The Last Stand*. The widgets scatter, get pulled into orbit and disappear until only the power button remains. It fights back. Press `Esc` to cancel.

![Pac-Man: The Last Stand animation on Waybar](screenshots/pacman-last-stand.gif)

[Watch Pac-Man demo (60 FPS)](screenshots/pacman-last-stand-60fps.mp4)

| Empty workspace | Kitty running Fastfetch on workspace 6 | SwayNC control center |
| :---: | :---: | :---: |
| ![Empty desktop](screenshots/blank-workspace.png) | ![Kitty with Fastfetch](screenshots/kitty-workspace6.png) | ![SwayNC control center](screenshots/swaync-cc.png) |

## Installation

The installer targets **Arch Linux**. The configuration uses **Hyprland 0.55+ Lua** and was tested with **Hyprland 0.57.2** and **Waybar 0.16.0** on Intel UHD graphics.

> [!IMPORTANT]
> The installer replaces matching configuration folders under `~/.config` and backs up previous versions to `~/.config/rice-backup-<timestamp>/`. Save any local edits under `~/.local/bin` and `~/.local/share/hypr-theme-manager` separately before installing.

With Git installed, clone the repository and preview the changes as your regular user.

```bash
git clone https://github.com/DeepanshuMehar/d33-rice.git
cd d33-rice
chmod +x install.sh
./install.sh --dry-run
```

Review the proposed changes and [installer](install.sh), then run the installation from the same directory.

```bash
./install.sh
```

Log out and select **Hyprland** at the login screen. During installation you can keep the **author's recommended Workspace 1 autostart** (`cava` with a live wallpaper gradient, `clock-rs` with adaptive wallpaper color, and **Aeri** / `ytm-rs`) or switch to a classic `kitty` + `firefox` + `thunar` startup. Press **Super + K** to search shortcuts or **Super + W** to choose a wallpaper.

| Installer option | Effect |
| --- | --- |
| `--dry-run` | Preview changes without installing packages or deploying files. |
| `--skip-packages` | Deploy the dotfiles and build the Waybar module using existing dependencies. |
| `--no-restart` | Skip the final Hyprland reload and Waybar restart. |

## Customization

- **Wallpaper** · Press `Super + W` to pick an image or `Super + Shift + W` for a random one (with random `awww` transitions). Both update the `hyprlock` background path safely, the active window border picks up an accent from the wallpaper, Waybar switches between black and white text for contrast, `cava` updates its 5-stop bar gradient live, and `clock-rs` writes an adaptive hex color to `~/.config/clock-rs/conf.toml`.
- **Themes** · Press `Super + Alt + T` to manage presets for Hyprland, Waybar, Rofi, SwayNC, wlogout, GTK3 (`xfce-polkit` privilege prompts & Thunar), and `rofi-askpass` (`SUDO_ASKPASS`). Use `Super + Shift + T` to switch presets from Rofi.
- **Waybar** · The three glass panels show workspace app icons, MPRIS playback controls and a system tray with dynamic Wi-Fi/brightness/battery icons and accent-tinted hover/active states. Clicking **Wi-Fi**, **Bluetooth**, **Volume**, **Mic** (right-click) or **Weather** opens an auto-sized Rofi dropdown (`360px`, or `420px` for Weather) anchored `6px` below that icon.
- **Typography & Notifications** · Uses **JetBrainsMono Nerd Font** across Waybar (`12.5px`), Kitty (`12pt`), Rofi (`10pt` rows / `11pt` prompts), and SwayNC (`11pt` body / `11pt` bold titles, with a 25% Portal 2 chime on new notifications).
- **The Last Stand** · The native GTK3 module `libwaybar_pacman.so` animates live widgets without taking screenshots or restarting Waybar. Adjust it in `~/.config/waybar/pacman-last-stand.conf`.

### Startup and refresh

Hyprland owns one Waybar per session. The bar reads its saved palette immediately and watches its stylesheet and CSS imports. Use `Super + Alt + R` to reload the panel and SwayNC. To replace the Waybar process after changing its GTK module, run `~/.config/waybar/scripts/session-waybar.sh restart`. When `theme_manager.lua` is active, it owns desktop `decoration` and layer rules while `hyprland.lua` skips duplicate fallbacks.

Wallpaper changes reuse palettes under `${XDG_CACHE_HOME:-~/.cache}/d33-rice/palettes`. Run `python3 ~/.config/hypr/scripts/wallpaper-theme.py --refresh` to recalculate the current wallpaper. The accent drives the focused border, and a muted shade plus `0.9` inactive opacity identifies unfocused windows without extra dimming (`dim_inactive = false`). Rofi launcher shortcuts (`Super + D`, `Super + G`, `Super + Ctrl + V`, `Super + Alt + V`, `Super + W`) also toggle an open menu closed when pressed again.

The dashboard and terminal shortcut share a Kitty process (isolated via `--instance-group dashboard`), and `Super + Shift + D` launches or restores the Workspace 1 dashboard on demand. Cava (`kitty-cava`) renders opaque without background blur at `60` FPS on AC or unknown power and `30` FPS on battery or while effects are paused. Aeri (`ytm-rs`) uses `0.84` frosted-glass opacity with blur enabled, and playback continues across workspaces.

If Aeri also registers an XDG login entry, add `NotShowIn=Hyprland;` to its user autostart entry while using the music dashboard. Other desktops can still launch Aeri normally.

## Laptop controls

| Control | What it does |
| --- | --- |
| Click the battery percentage | Cycle through the profiles available from `power-profiles-daemon`. |
| Click **`hyprpower`** (or `Super + F11`) | Pause blur, shadows and animations. The red icon indicates that effects are paused. Toggle again to restore the current theme. CPU/GPU scaling and power profiles remain under system control. |
| Left-click / right-click **Weather** | Open today's details (left) or a 7-day Open-Meteo forecast (right) for your current location. |
| Left-click / right-click **Volume** | Open the audio dropdown (presets + sink switching) or toggle mute. Right-click **Mic** for input controls. |
| Left-click the sun or moon | Toggle night light with `hyprsunset` (default `4500 K`). |
| Right-click the sun or moon | Cycle through `4500 K`, `3500 K` and `6000 K`. |
| CPU indicator | Show utilization and the hottest CPU reading every seven seconds. The combined widget discovers Intel or AMD hwmon sensors and falls back to CPU thermal zones. |

**Process prioritization.** The installer includes `ananicy-cpp` with `cachyos-ananicy-rules` (optional AUR package) to tune `nice`, `ionice` and `oom_score_adj` automatically — prioritizing Hyprland, PipeWire, Kitty and active UI while keeping background work from starving the desktop. It does not conflict with `power-profiles-daemon` or `thermald`.

**Idle timers** run from the last input. The screen dims after 12 minutes, locks after 15, turns off after 17 (with `mouse_move_enables_dpms` and `key_press_enables_dpms` enabled for reliable wake), and the laptop suspends after 30. Adjust these defaults in [the Hyprland configuration folder](.config/hypr/).

Blur is limited to desktop UI layers. Regular application windows have blur disabled to reduce GPU work.

## Shortcuts

`Super` is usually the Windows key. Press `Super + K` for the searchable list.

| Keys | Action |
| --- | --- |
| `Super + Return` | Open Kitty |
| `Super + D` | Launch an application |
| `Super + Shift + D` | Launch / restore Music Dashboard (Workspace 1) |
| `Super + E` | Open Thunar |
| `Super + B` | Open Firefox |
| `Super + Q` or `Super + C` | Close the focused window |
| `Super + 1–0` | Switch workspaces |
| `Super + N` | Open the notification center |
| `Super + Alt + L` | Lock the screen |
| `Super + X` or `Super + Shift + E` | Toggle the power menu |

<details>
<summary>Windows and workspaces</summary>

| Keys | Action |
| --- | --- |
| `Super + Arrows` | Move focus |
| `Shift + Arrows` | Resize the window |
| `Super + Alt + H/J/K/Down` | Swap left, right, up or down |
| `Shift + 1–0` | Move the window to a workspace |
| `Super + F` | Toggle fullscreen |
| `Super + V` or `Super + Shift + Space` | Toggle floating |
| `Super + J` | Toggle split direction in dwindle |
| `Super + P` | Toggle pseudotiling |
| `Super + S` | Toggle the scratchpad |
| `Super + Alt + S` | Move the window to the scratchpad |

</details>

<details>
<summary>Clipboard, capture and session controls</summary>

| Keys | Action |
| --- | --- |
| `Super + G` | Pick an emoji |
| `Super + Ctrl + V` or `Super + Alt + V` | Browse clipboard history with image previews |
| `Print` or `Super + Shift + S` | Copy a selected region |
| `Super + Print` | Save and copy a full-screen screenshot |
| `Super + T` | Extract text from a region with Tesseract and copy it |
| `Super + Alt + R` | Reload Waybar and SwayNC |
| `Super + Ctrl + B` | Toggle Waybar visibility |
| `Super + F11` | Toggle `hyprpower` performance mode |
| `Super + Shift + M` | Exit Hyprland |

</details>

## Memory usage

One snapshot on a **Dell Latitude 3410** with an Intel Core i5-10310U, Intel UHD graphics (`i915`), 7.5 GiB of RAM and a 1920 × 1080 display at 1.2× scale.

| Process | Reported RSS |
| --- | ---: |
| Hyprland | 88.5 MB |
| swaync | 69.2 MB |
| waybar with the GTK3 module loaded | 45.7 MB |
| hyprsunset | 5.3 MB |
| awww-daemon | 2.0 MB |
| **Sum of these five processes** | **210.7 MB** |

RSS includes shared pages, so adding the numbers can count some memory more than once. This snapshot excludes Firefox, hypridle, other session services and the rest of the OS. Separately, `ananicy-cpp` measured ~13.3 MB RSS and the optional Cloudflare WARP tray process measured 98.7 MB.

To inspect the same process names on your machine, run the following in a Hyprland session. The RSS column is in KiB.

```bash
ps -C Hyprland,swaync,waybar,hyprsunset,awww-daemon -o pid,comm,rss --sort=-rss
```

**Boot time (`systemd-analyze`):** `895ms` (kernel) + `1.663s` (initrd) + `4.580s` (userspace) — `graphical.target` reached in **4.58s** (`18.483s` total including `7.211s` firmware and `4.133s` loader). Boot timings are hardware-dependent and vary across SSDs, BIOS firmware, and bootloader timeouts.

## Configuration files

| Location | What to edit |
| --- | --- |
| [Hyprland](.config/hypr/) | Lua configuration, window rules, shortcuts, idle timers and lock screen |
| [Waybar](.config/waybar/) | Panel layout, glass styling, indicators and Easter egg |
| [Rofi](.config/rofi/) | Launcher, emoji, clipboard and wallpaper menus |
| [SwayNC](.config/swaync/) and [wlogout](.config/wlogout/) | Notifications, quick settings and power menu |
| [Kitty](.config/kitty/), [cava](.config/cava/), [clock-rs](.config/clock-rs/) and [Fastfetch](.config/fastfetch/) | Terminal shortcuts, audio visualizer gradient, adaptive clock and system info |
| [GTK 3](.config/gtk-3.0/) and [GTK 4](.config/gtk-4.0/) | Dark theme and JetBrainsMono Nerd Font settings |
| [Theme Manager](.local/share/hypr-theme-manager/) and [launchers](.local/bin/) | Theme profiles, GUI and quick switcher |

## Recommended apps

Optional GUI companions that pair well with this rice:

- **[Aeri (`ytm-rs`)](https://github.com/grapedjuice/aeri)** — YouTube Music player used in the right pane of the Workspace 1 music dashboard (`~/.config/hypr/hyprland.lua` already includes the `0.84` frosted-glass rule for `class = "^ytm-rs$"`).
  ```bash
  curl -fsSL https://raw.githubusercontent.com/grapedjuice/aeri/main/linux/install.sh | sh
  ```
- **[GT-STACER](https://github.com/SalehGNUTUX/GT-STACER)** — Modern C++17 / Qt 6 Linux system optimizer and monitor (`hwmon` sensors, systemd services, package/cache cleaner, and resource dashboard). Install the AppImage or Flatpak from [GitHub Releases](https://github.com/SalehGNUTUX/GT-STACER/releases); `~/.config/hypr/hyprland.lua` already includes the `0.84` frosted-glass rule.

## Restore configs

To remove **only the Waybar Easter egg**, run the bundled script.

```bash
~/.config/waybar/scripts/pacman-last-stand-uninstall.sh
```

To return to your previous configuration, log out of Hyprland and use another session or a TTY.

1. Find the matching backup with `ls -dt ~/.config/rice-backup-*/` and inspect its contents.
2. Move the current rice folders you want to replace to a separate location. Copy the corresponding backed-up folders into `~/.config/`. For example, restore the saved `waybar` folder to `~/.config/waybar`.
3. Review files installed under `~/.local` and any new folders that had no previous version. Restore your own copies where applicable.
4. Log back in. Restoring configuration files leaves installed packages in place.

## Credits

- Base dotfiles & Lua structure inspired by [LUCKYS1NGHH/dotfiles](https://github.com/LUCKYS1NGHH/dotfiles)
- Core Wayland/desktop stack: [Hyprland](https://github.com/hyprwm/Hyprland), [Waybar](https://github.com/Alexays/Waybar), [SwayNC](https://github.com/ErikReider/SwayNotificationCenter), [Rofi](https://github.com/davatorium/rofi), [Kitty](https://github.com/kovidgoyal/kitty), [wlogout](https://github.com/ArtsyMacaw/wlogout), and [awww](https://codeberg.org/LGFae/awww)
- Dashboard & system utilities: [cava](https://github.com/karlstav/cava), [clock-rs](https://crates.io/crates/clock-rs), [Aeri (`ytm-rs`)](https://github.com/grapedjuice/aeri), [ananicy-cpp](https://gitlab.com/ananicy-cpp/ananicy-cpp), [cachyos-ananicy-rules](https://github.com/CachyOS/ananicy-rules), and [JetBrainsMono Nerd Font](https://www.nerdfonts.com/)
- Boot & login themes: [bsol](https://github.com/harishnkr/bsol) (GRUB), [plymouth-theme-arch-darwin](https://github.com/ArmoredVortex/plymouth-theme-arch-darwin) (Plymouth), and [qylock](https://github.com/Darkkal44/qylock) (SDDM)
