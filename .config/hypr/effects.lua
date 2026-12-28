-- The session marker survives a config reload. Capture the freshly loaded theme
-- each time so changing profiles while effects are paused restores that profile.
local runtime = os.getenv("XDG_RUNTIME_DIR")
local session = os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
local marker = runtime and session and (runtime .. "/hypr/" .. session .. "/rice-effects-off")
local previous

function rice_effects(action)
    assert(marker, "Hyprland session unavailable")
    if action == "toggle" then action = previous and "off" or "on" end
    if action == "on" and not previous then
        local saved = {
            animations = { enabled = hl.get_config("animations.enabled") },
            decoration = {
                blur = { enabled = hl.get_config("decoration.blur.enabled") },
                shadow = { enabled = hl.get_config("decoration.shadow.enabled") },
            },
        }
        local file = assert(io.open(marker, "w"))
        file:close()
        hl.config({ animations = { enabled = false }, decoration = {
            blur = { enabled = false }, shadow = { enabled = false },
        } })
        previous = saved
    elseif action == "off" and previous then
        hl.config(previous)
        assert(os.remove(marker))
        previous = nil
    end
end

local file = marker and io.open(marker, "r")
if file then
    file:close()
    rice_effects("on")
end
