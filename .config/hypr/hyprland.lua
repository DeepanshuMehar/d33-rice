-- d33-rice Hyprland Lua Configuration (https://github.com/DeepanshuMehar/d33-rice)
-- Maintained by DeepanshuMehar (@d33)

local colors = require("colors")
local MAX_ZOOM = 3
local MIN_ZOOM = 1
local ZOOM_TOGGLE_FACTOR = 1.5

------------------
---- MONITORS ----
------------------

-- See https://wiki.hypr.land/Configuring/Basics/Monitors/
hl.monitor({
	output = "",
	mode = "preferred",
	position = "auto",
	scale = 1.2,
})

---------------------
---- MY PROGRAMS ----
---------------------

-- Set programs that you use
local terminal = "kitty --single-instance"
local fileManager = "thunar"
local browser = "firefox"
local menu = "rofi"

-------------------
---- AUTOSTART ----
-------------------

-- See https://wiki.hypr.land/Configuring/Basics/Autostart/

-- Autostart necessary processes (like notifications daemons, status bars, etc.)
-- Or execute your favorite apps at launch like this:

hl.on("hyprland.start", function()
	hl.exec_cmd("~/.config/hypr/scripts/ws1-autostart.sh")
	hl.exec_cmd("~/.config/waybar/scripts/session-waybar.sh")
	hl.exec_cmd("hyprsunset -t 4500")
	hl.exec_cmd("hypridle")
	hl.exec_cmd("awww-daemon")
	hl.exec_cmd("wl-paste --type text --watch cliphist -max-items 2000 store")
	hl.exec_cmd("wl-paste --type image --watch cliphist -max-items 2000 store")
	hl.exec_cmd("swaync")
	hl.exec_cmd("sh -c 'pgrep -x xfce-polkit >/dev/null || GTK_THEME=adw-gtk3-dark /usr/lib/xfce-polkit/xfce-polkit'")
	hl.exec_cmd("sh -c 'warp-cli connect >/dev/null 2>&1; warp-taskbar'")
	hl.exec_cmd("python3 ~/.config/hypr/scripts/wallpaper-theme.py --wait")
end)

-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------

-- See https://wiki.hypr.land/Configuring/Advanced-and-Cool/Environment-variables/

hl.env("XCURSOR_THEME", "breeze_cursors")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("GTK_THEME", "adw-gtk3-dark")
hl.env("SUDO_ASKPASS", os.getenv("HOME") .. "/.local/bin/rofi-askpass")

-----------------------
----- PERMISSIONS -----
-----------------------

-- See https://wiki.hypr.land/Configuring/Advanced-and-Cool/Permissions/
-- Please note permission changes here require a Hyprland restart and are not applied on-the-fly
-- for security reasons

-- hl.config({
--   ecosystem = {
--     enforce_permissions = true,
--   },
-- })

-- hl.permission("/usr/(bin|local/bin)/grim", "screencopy", "allow")
-- hl.permission("/usr/(lib|libexec|lib64)/xdg-desktop-portal-hyprland", "screencopy", "allow")
-- hl.permission("/usr/(bin|local/bin)/hyprpm", "plugin", "allow")

hl.config({
	decoration = {
		dim_inactive = false,
		dim_around = 0.30,
		dim_special = 0.20,
		dim_strength = 0.1,
	},
})

-----------------------
---- LOOK AND FEEL ----
-----------------------

local has_theme_manager = package.searchpath("theme_manager", package.path) ~= nil
local LIQUID_GLASS_ACRYLIC = true -- Fallback when theme_manager.lua is absent

local blurConfig = LIQUID_GLASS_ACRYLIC
		and {
			enabled = true,
			variant = 8, -- native "acrylic" optical lens blur
			size = 4,
			passes = 1, -- single-pass soft diffusion with low GPU overhead
			new_optimizations = true,
			ignore_opacity = true,
			xray = false,
			vibrancy = 0.16,
			vibrancy_darkness = 0.12,
			brightness = 0.96,
			contrast = 0.98,
			noise = 0.006,
			popups = false,
			special = false,
			acrylic = {
				refraction = 8, -- subtle optical refraction near edges
				bulb = 20, -- narrow edge bevel width
				clarity = 0.90, -- clear glass interior
				aberration = 0.004, -- ultra-subtle edge dispersion
				tint = colors.acrylic_tint or "rgba(14161a12)",
			},
		}
	or {
		enabled = true,
		variant = 0, -- low-resource "kawase" fallback
		size = 3,
		passes = 1,
		new_optimizations = true,
		ignore_opacity = true,
		xray = false,
		vibrancy = 0.14,
		vibrancy_darkness = 0.10,
		brightness = 0.96,
		contrast = 0.96,
		noise = 0.0,
		popups = false,
		special = false,
	}

-- Refer to https://wiki.hypr.land/Configuring/Basics/Variables/
hl.config({
	general = {
		gaps_in = 2,
		gaps_out = 4,

		border_size = 2,

		col = {
			active_border = colors.active_border,
			inactive_border = colors.inactive_border,
		},

		-- Set to true to enable resizing windows by clicking and dragging on borders and gaps
		resize_on_border = true,

		-- Please see https://wiki.hypr.land/Configuring/Advanced-and-Cool/Tearing/ before you turn this on
		allow_tearing = false,

		layout = "dwindle",
	},

	decoration = {
		rounding_power = 3,

		-- Change transparency of focused and unfocused windows
		active_opacity = 1.0,
		inactive_opacity = 0.90,
	},

	render = {
		direct_scanout = 0,
	},

	animations = {
		enabled = true,
	},
})

if not has_theme_manager then
	hl.config({
		decoration = {
			rounding = 12,
			shadow = {
				enabled = true,
				range = 4,
				render_power = 4,
				color = colors.shadow,
			},
			blur = blurConfig,
		},
	})
end

-- Default curves and animations, see https://wiki.hypr.land/Configuring/Advanced-and-Cool/Animations/

-- Curves
hl.curve("easeOutQuint", { type = "bezier", points = { { 0.15, 1 }, { 0.29, 1 } } })
hl.curve("linear", { type = "bezier", points = { { 0.24, 0.10 }, { 1, 1 } } })
hl.curve("almostLinear", { type = "bezier", points = { { 0.18, 0.10 }, { 0.80, 1 } } })
hl.curve("quick", { type = "bezier", points = { { 0.22, 0 }, { 0.2, 1 } } })
hl.curve("overshot", { type = "bezier", points = { { 0.04, 0.8 }, { 0.3, 1.08 } } })
hl.curve("bounce", { type = "bezier", points = { { 0.05, 0.5 }, { 0.1, 1.1 } } })
hl.curve("smoothZoom", { type = "bezier", points = { { 0.22, 0.61 }, { 0.36, 1 } } })

-- Animations
hl.animation({ leaf = "global", enabled = true, speed = 1, bezier = "default" })
hl.animation({ leaf = "border", enabled = true, speed = 5.35, bezier = "easeOutQuint" })
hl.animation({ leaf = "windows", enabled = true, speed = 4.8, bezier = "easeOutQuint", style = "popin 85%" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 1.5, bezier = "easeOutQuint", style = "popin 95%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 3.2, bezier = "bounce", style = "popin 60%" })
hl.animation({ leaf = "fadeIn", enabled = true, speed = 1.70, bezier = "almostLinear" })
hl.animation({ leaf = "fadeOut", enabled = true, speed = 1.5, bezier = "almostLinear" })
hl.animation({ leaf = "fade", enabled = true, speed = 3, bezier = "quick" })
hl.animation({ leaf = "layers", enabled = true, speed = 2.0, bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 1.6, bezier = "easeOutQuint", style = "slide top" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 1.1, bezier = "easeOutQuint", style = "slide top" })
hl.animation({ leaf = "fadeLayersIn", enabled = true, speed = 1.2, bezier = "almostLinear" })
hl.animation({ leaf = "fadeLayersOut", enabled = true, speed = 1.0, bezier = "almostLinear" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2.5, bezier = "overshot" })
hl.animation({ leaf = "workspacesIn", enabled = true, speed = 2.8, bezier = "overshot", style = "slidefade 10%" })
hl.animation({ leaf = "workspacesOut", enabled = true, speed = 2.8, bezier = "overshot", style = "slidefade 10%" })
hl.animation({ leaf = "zoomFactor", enabled = true, speed = 2.2, bezier = "smoothZoom" })

-- Ref https://wiki.hypr.land/Configuring/Basics/Workspace-Rules/
-- "Smart gaps" / "No gaps when only"
-- uncomment all if you wish to use that.
-- hl.workspace_rule({ workspace = "w[tv1]", gaps_out = 0, gaps_in = 0 })
-- hl.workspace_rule({ workspace = "f[1]",   gaps_out = 0, gaps_in = 0 })
-- hl.window_rule({
--     name  = "no-gaps-wtv1",
--     match = { float = false, workspace = "w[tv1]" },
--     border_size = 0,
--     rounding    = 0,
-- })
-- hl.window_rule({
--     name  = "no-gaps-f1",
--     match = { float = false, workspace = "f[1]" },
--     border_size = 0,
--     rounding    = 0,
-- })

-- See https://wiki.hypr.land/Configuring/Layouts/Dwindle-Layout/ for more
hl.config({
	dwindle = {
		preserve_split = true, -- You probably want this
	},
})

-- See https://wiki.hypr.land/Configuring/Layouts/Master-Layout/ for more
hl.config({
	master = {
		new_status = "master",
	},
})

-- See https://wiki.hypr.land/Configuring/Layouts/Scrolling-Layout/ for more
hl.config({
	scrolling = {
		fullscreen_on_one_column = true,
	},
})

----------------
----  MISC  ----
----------------

hl.config({
	misc = {
		force_default_wallpaper = 0, -- Disabled since awww manages wallpapers
		disable_hyprland_logo = true,
		disable_splash_rendering = true,
		mouse_move_enables_dpms = true,
		key_press_enables_dpms = true,
	},
})

---------------
---- INPUT ----
---------------

hl.config({
	input = {
		kb_layout = "us",
		kb_variant = "",
		kb_model = "",
		kb_options = "",
		kb_rules = "",

		repeat_rate = 55,
		repeat_delay = 390,
		follow_mouse = 1,

		sensitivity = 0.05, -- -1.0 - 1.0, 0 means no modification.

		touchpad = {
			natural_scroll = true,
		},
	},
})

hl.gesture({
	fingers = 3,
	direction = "horizontal",
	action = "workspace",
})

---------------------
---- KEYBINDINGS ----
---------------------

local mainMod = "SUPER" -- Sets "Windows" key as main modifier

-- Example binds, see https://wiki.hypr.land/Configuring/Basics/Binds/ for more

-- Binds for screenshot & text extractor (OCR) — uses clean grim+slurp wrapper
hl.bind("Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh region"))
hl.bind(mainMod .. " + SHIFT + S", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh region"))
hl.bind(mainMod .. " + Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh full"))
hl.bind(mainMod .. " + T", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh ocr"))

-- Binds for Apps & System (includes Kool Dots style shortcuts)
hl.bind(mainMod .. " + Return", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + B", hl.dsp.exec_cmd(browser))
hl.bind(mainMod .. " + Q", hl.dsp.window.close())
hl.bind(mainMod .. " + C", hl.dsp.window.close())
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen(0))
hl.bind(mainMod .. " + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mainMod .. " + SHIFT + space", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mainMod .. " + J", hl.dsp.layout("togglesplit"))
hl.bind(mainMod .. " + SHIFT + E", hl.dsp.exec_cmd("pkill -x wlogout || wlogout"))
hl.bind(mainMod .. " + X", hl.dsp.exec_cmd("pkill -x wlogout || wlogout"))
hl.bind(mainMod .. " + ALT + L", hl.dsp.exec_cmd("hyprlock"))
hl.bind(
	mainMod .. " + ALT + R",
	hl.dsp.exec_cmd(
		"~/.config/waybar/scripts/session-waybar.sh reload; swaync-client -rs"
	)
)
hl.bind(mainMod .. " + CTRL + B", hl.dsp.exec_cmd("pkill -SIGUSR1 -u $(id -u) --env HYPRLAND_INSTANCE_SIGNATURE=$HYPRLAND_INSTANCE_SIGNATURE -x waybar"))
hl.bind(mainMod .. " + D", hl.dsp.exec_cmd("pkill -x rofi || ~/.config/rofi/applauncher/launcher.sh"))
hl.bind(mainMod .. " + G", hl.dsp.exec_cmd("pkill -x rofi || ~/.config/rofi/emoji/launcher.sh"))
hl.bind(mainMod .. " + CTRL + V", hl.dsp.exec_cmd("pkill -x rofi || ~/.config/rofi/cliphist/launcher.sh"))
hl.bind(mainMod .. " + ALT + V", hl.dsp.exec_cmd("pkill -x rofi || ~/.config/rofi/cliphist/launcher.sh"))
hl.bind(mainMod .. " + W", hl.dsp.exec_cmd("pkill -x rofi || ~/.config/rofi/wallpaper-changer/launcher.sh"))
hl.bind(mainMod .. " + SHIFT + W", hl.dsp.exec_cmd("~/.config/waybar/scripts/wallpaper-change.sh"))
hl.bind(mainMod .. " + SHIFT + M", hl.dsp.exit())
hl.bind(mainMod .. " + N", hl.dsp.exec_cmd("swaync-client -t"))
hl.bind(mainMod .. " + K", hl.dsp.exec_cmd("~/.config/hypr/scripts/keybinds-cheatsheet.sh"))
hl.bind(mainMod .. " + SHIFT + D", hl.dsp.exec_cmd("~/.config/hypr/scripts/ws1-autostart.sh"))
hl.bind(mainMod .. " + F11", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/perf-mode toggle"))
hl.bind(mainMod .. " + SHIFT + T", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/hypr-theme-popup"))
hl.bind(mainMod .. " + ALT + T", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/hypr-theme-manager"))
hl.bind(
	mainMod .. " + ALT + C",
	hl.dsp.exec_cmd("kitty --single-instance --instance-group fend --class fend --title fend -e " .. os.getenv("HOME") .. "/.local/bin/fend")
)

-- pseudotile
hl.bind(mainMod .. " + P", hl.dsp.window.pseudo())

-- Move focus with mainMod + arrow keys
hl.bind(mainMod .. " + left", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up", hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down", hl.dsp.focus({ direction = "down" }))

-- Adjust tiling window width/height
hl.bind(mainMod .. " + SHIFT + right", hl.dsp.window.resize({ x = 50, y = 0, relative = true }))
hl.bind(mainMod .. " + SHIFT + left", hl.dsp.window.resize({ x = -50, y = 0, relative = true }))
hl.bind(mainMod .. " + SHIFT + up", hl.dsp.window.resize({ x = 0, y = -50, relative = true }))
hl.bind(mainMod .. " + SHIFT + down", hl.dsp.window.resize({ x = 0, y = 50, relative = true }))

-- Swap windows
hl.bind(mainMod .. " + ALT + H", hl.dsp.window.swap({ direction = "l" }))
hl.bind(mainMod .. " + ALT + J", hl.dsp.window.swap({ direction = "r" }))
hl.bind(mainMod .. " + ALT + K", hl.dsp.window.swap({ direction = "u" }))
hl.bind(mainMod .. " + ALT + Down", hl.dsp.window.swap({ direction = "d" }))

-- Magnifier (macOS-style smooth proportional zoom)

hl.config({ cursor = { zoom_detached_camera = false, zoom_disable_aa = false } })

local function zoom(factor)
	local current = hl.get_config("cursor.zoom_factor")
	if factor ~= nil then
		current = current * factor
	elseif current > MIN_ZOOM + 0.01 then
		current = MIN_ZOOM
	else
		current = ZOOM_TOGGLE_FACTOR
	end
	current = math.max(MIN_ZOOM, math.min(MAX_ZOOM, current))
	hl.config({ cursor = { zoom_factor = current } })
end

hl.bind("SUPER + Z", function()
	zoom(nil)
end)
hl.bind("SUPER + SHIFT + Z", function()
	hl.config({ cursor = { zoom_factor = MIN_ZOOM } })
end)
hl.bind("SUPER + equal", function()
	zoom(1.12)
end, { repeating = true })
hl.bind("SUPER + KP_ADD", function()
	zoom(1.12)
end, { repeating = true })
hl.bind("SUPER + minus", function()
	zoom(1 / 1.12)
end, { repeating = true })
hl.bind("SUPER + SHIFT + mouse_up", function()
	zoom(1.07)
end)
hl.bind("SUPER + SHIFT + mouse_down", function()
	zoom(1 / 1.07)
end)

-- Switch workspaces with mainMod + [0-9]
-- Move active window to a workspace with mainMod + SHIFT + [0-9]
for i = 1, 10 do
	local key = i % 10 -- 10 maps to key 0
	hl.bind(mainMod .. " + " .. key, hl.dsp.focus({ workspace = i }))
	hl.bind(mainMod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }))
end

-- Example special workspace (scratchpad)
hl.bind(mainMod .. " + S", hl.dsp.workspace.toggle_special("magic"))
hl.bind(mainMod .. " + ALT + S", hl.dsp.window.move({ workspace = "special:magic" }))

-- Scroll through existing workspaces with mainMod + scroll
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
hl.bind(mainMod .. " + mouse_up", hl.dsp.focus({ workspace = "e-1" }))

-- Move/resize windows with mainMod + LMB/RMB and dragging
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Laptop multimedia keys for volume and LCD brightness
hl.bind(
	"XF86AudioRaiseVolume",
	hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"),
	{ locked = true, repeating = true }
)
hl.bind(
	"XF86AudioLowerVolume",
	hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),
	{ locked = true, repeating = true }
)
hl.bind(
	"XF86AudioMute",
	hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),
	{ locked = true, repeating = true }
)
hl.bind(
	"XF86AudioMicMute",
	hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),
	{ locked = true, repeating = true }
)
hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), { locked = true, repeating = true })

-- Requires playerctl
hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })
hl.bind(
	"XF86Calculator",
	hl.dsp.exec_cmd("kitty --single-instance --instance-group fend --class fend --title fend -e " .. os.getenv("HOME") .. "/.local/bin/fend")
)

--------------------------------
---- WINDOWS AND WORKSPACES ----
--------------------------------

-- See https://wiki.hypr.land/Configuring/Basics/Window-Rules/
-- and https://wiki.hypr.land/Configuring/Basics/Workspace-Rules/

-- Example window rules that are useful

local suppressMaximizeRule = hl.window_rule({
	-- Ignore maximize requests from all apps. You'll probably like this.
	name = "suppress-maximize-events",
	match = { class = ".*" },

	suppress_event = "maximize",
})
-- suppressMaximizeRule:set_enabled(false)

hl.window_rule({
	-- Fix some dragging issues with XWayland
	name = "fix-xwayland-drags",
	match = {
		class = "^$",
		title = "^$",
		xwayland = true,
		float = true,
		fullscreen = false,
		pin = false,
	},

	no_focus = true,
})

-- Layer rules also return a handle.
-- local overlayLayerRule = hl.layer_rule({
--     name  = "no-anim-overlay",
--     match = { namespace = "^my-overlay$" },
--     no_anim = true,
-- })
-- overlayLayerRule:set_enabled(false)

-- Hyprland-run windowrule
hl.window_rule({
	name = "move-hyprland-run",
	match = { class = "hyprland-run" },

	move = "20 monitor_h-120",
	float = true,
})

hl.window_rule({
	name = "utilities",
	match = {
		class = "vlc|mpv|swayimg|fcitx5-config-qt",
	},

	float = true,
	size = "980 650",
	center = true,
})

hl.window_rule({
	name = "pavufloat",
	match = {
		class = "pavucontrol|org.pulseaudio.pavucontrol",
	},

	float = true,
	size = "600 400",
	center = true,
})

hl.window_rule({
	name = "brave-windows",
	match = {
		class = "brave-browser",
		title = "Sign in|Signin|OAuth|Connect|Authorize|Pop-up|open",
	},

	float = true,
	size = "500 600",
	center = true,
})

hl.window_rule({
	name = "browser-file-mgr",
	match = {
		class = "xdg-desktop-portal-gtk",
		title = ".*wants to open*.|.*wants to save*.|Pop-up|open",
	},

	float = true,
	size = "800 550",
	center = true,
})

hl.window_rule({
	name = "thunar-progress-popup",
	match = {
		class = "^(thunar|Thunar)$",
		title = "^(File Operation Progress|Confirm to replace files)$",
	},

	float = true,
	size = "440 190",
	center = true,
})

hl.window_rule({
	name = "thunar-dialogs",
	match = {
		class = "^(thunar|Thunar)$",
		title = "^(Create New Folder|Rename.*|.*Properties)$",
	},

	float = true,
	center = true,
})

hl.window_rule({
	name = "hypr-theme-manager",
	match = {
		class = "dev.d33.HyprThemeManager",
	},

	float = true,
	size = "1140 700",
	center = true,
})

-- Liquid Glass layer rules (fallback only when theme_manager.lua is absent)
hl.layer_rule({ name = "selection-no-anim", match = { namespace = "^selection$" }, no_anim = true })
if not has_theme_manager then
	hl.layer_rule({ name = "waybar-liquid-glass", match = { namespace = "^waybar$" }, blur = true, ignore_alpha = 0.10 })
	hl.layer_rule({
		name = "rofi-liquid-glass",
		match = { namespace = "^rofi$" },
		blur = true,
		ignore_alpha = 0.12,
		animation = "slide top",
	})
	hl.layer_rule({
		name = "logout-liquid-glass",
		match = { namespace = "^logout_dialog$" },
		blur = true,
		ignore_alpha = 0.12,
		animation = "fade",
	})
	hl.layer_rule({
		name = "swaync-notifications-liquid-glass",
		match = { namespace = "^swaync-notification-window$" },
		blur = true,
		ignore_alpha = 0.12,
		animation = "fade",
	})
	hl.layer_rule({
		name = "swaync-cc-liquid-glass",
		match = { namespace = "^swaync-control-center$" },
		blur = true,
		ignore_alpha = 0.12,
		animation = "fade",
	})
end

-- Restrict blur overhead on large application windows
hl.window_rule({
	name = "no-blur-general-windows",
	match = { class = ".*" },
	no_blur = true,
})

-- Isolate dashboard Kitty instances by class so normal terminals stay on the active workspace.
hl.window_rule({
    name = "dashboard-terminals",
    match = { class = "^(kitty-cava|kitty-clock)$" },
    workspace = "1",
})

-- Mini window rules
hl.window_rule({
	match = { class = "^(kitty|kitty-clock)$" },
	opacity = "0.90 override 0.90",
	rounding = 15,
	no_blur = false,
})

hl.window_rule({
	name = "cava-opaque",
	match = { class = "^kitty-cava$" },
	opacity = "1.0 override 1.0",
	rounding = 15,
	no_blur = true,
})

hl.window_rule({
	name = "aeri-glass",
	match = { class = "^ytm-rs$" },
	opacity = "0.84 override 0.84",
	rounding = 15,
	no_blur = false,
})

hl.window_rule({
	name = "gt-stacer-glass",
	match = { class = "^(.*[Ss]tacer.*)$" },
	opacity = "0.84 override 0.84",
	rounding = 15,
	no_blur = false,
})

hl.window_rule({
	name = "firefox-glass",
	match = { class = "^(firefox|Firefox|firefox-esr)$" },
	opacity = "0.95 override 0.95",
	rounding = 15,
})

hl.window_rule({
	name = "polkit-glass",
	match = { class = "(?i).*polkit.*" },
	float = true,
	center = true,
	opacity = "0.86 override 0.86",
	rounding = 16,
	no_blur = false,
})

hl.window_rule({
	name = "fend-calculator",
	match = { class = "fend" },
	float = true,
	size = "560 400",
	center = true,
	opacity = "0.90 override 0.90",
	rounding = 15,
	no_blur = false,
})

pcall(require, "theme_manager")
require("effects")
