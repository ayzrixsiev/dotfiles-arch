-- See https://wiki.hypr.land/Configuring/Basics/Monitors/
-- List current monitors and supported resolutions with: hyprctl monitors all

local omarchy_gdk_scale = 1

hl.env("GDK_SCALE", tostring(omarchy_gdk_scale))

-- Fallback for any external display that gets plugged in.
-- Safe 1080p@60 mirror of the laptop screen: HDMI is wired to the NVIDIA GPU
-- while the panel is on Intel, so high refresh/res over HDMI lagged or blanked.
hl.monitor({ output = "", mode = "1920x1080@60", position = "auto", scale = 1, mirror = "eDP-1" })

-- Built-in panel (BOE 0x094D). Integer scale 1 (native 1920x1080): this is
-- the user's preferred everyday scale. GDK_SCALE above must match this value
-- or apps that fall back to X11/XWayland (Do popup, AnyDesk) render at the
-- wrong scale and mis-size their surfaces.
hl.monitor({ output = "eDP-1", mode = "1920x1080@144", position = "auto", scale = 1 })
