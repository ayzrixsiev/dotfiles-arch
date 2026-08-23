-- See https://wiki.hypr.land/Configuring/Basics/Monitors/
-- List current monitors and supported resolutions with: hyprctl monitors all

local omarchy_gdk_scale = 2

hl.env("GDK_SCALE", tostring(omarchy_gdk_scale))

-- Fallback for any external display that gets plugged in.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })

-- Built-in panel (BOE 0x094D). 1.2 rather than the 2x default: 1920x1080 at
-- 1.2 divides exactly into a 1600x900 logical space, which is a lot more
-- usable room than the 960x540 that scale 2 gives.
hl.monitor({ output = "eDP-1", mode = "1920x1080@144", position = "auto", scale = 1.2 })
