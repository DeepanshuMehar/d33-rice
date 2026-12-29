-- Managed by Hypr Theme Manager (do not edit manually; regenerated on Apply Theme)
hl.config({
  decoration = {
    rounding = 16,
    shadow = {
      enabled = true,
      range = 4,
      render_power = 3,
      color = "rgba(0000002f)",
    },
    blur = {
      enabled = true,
      variant = 0,
      size = 4,
      passes = 1,
      new_optimizations = true,
      ignore_opacity = true,
      xray = false,
      brightness = 0.98,
      contrast = 0.98,
      vibrancy = 0.16,
      vibrancy_darkness = 0.10,
      noise = 0.0,
      popups = false,
      special = false,
    },
  },
})

hl.layer_rule({ name = "tm-waybar", match = { namespace = "^waybar$" }, blur = true, ignore_alpha = 0.08 })
hl.layer_rule({ name = "tm-rofi", match = { namespace = "^rofi$" }, blur = true, ignore_alpha = 0.10, animation = "slide top" })
hl.layer_rule({ name = "tm-swaync-notif", match = { namespace = "^swaync-notification-window$" }, blur = true, ignore_alpha = 0.10, animation = "fade" })
hl.layer_rule({ name = "tm-swaync-cc", match = { namespace = "^swaync-control-center$" }, blur = true, ignore_alpha = 0.10, animation = "fade" })
hl.layer_rule({ name = "tm-wlogout", match = { namespace = "^logout_dialog$" }, blur = true, ignore_alpha = 0.10, animation = "fade" })
hl.window_rule({
  name = "tm-thunar",
  match = { class = "^(thunar|Thunar)$" },
  opacity = "0.86 override 0.86",
  rounding = 16,
  no_blur = false,
})

hl.layer_rule({ name = "tm-osd", match = { namespace = "^osd-pill$" }, blur = true, ignore_alpha = 0.08 })
