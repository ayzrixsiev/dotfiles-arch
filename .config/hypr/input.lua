-- Keep only your personal input overrides here. Uncommented settings below
-- replace Omarchy's defaults.
-- See https://wiki.hypr.land/Configuring/Basics/Variables/#input

hl.config({
  input = {
    -- US and Russian layouts, switched with Left Alt + Shift.
    kb_layout = "us,ru",

    -- Omarchy's default is "compose:caps,shift:both_capslock_cancel", which
    -- turns Caps Lock into the Compose key and so disables normal caps locking
    -- (and its LED). Dropped here so Caps Lock behaves as Caps Lock. The
    -- trade-off: ~/.XCompose shortcuts have no Compose key to trigger them.
    kb_options = "grp:alt_shift_toggle",

    -- Slower than Omarchy's 250 default, so a held key waits longer to repeat.
    repeat_delay = 600,

    touchpad = {
      -- Natural (inverse) scrolling.
      natural_scroll = true,

      -- Omarchy defaults this to true, which disables the bottom corner
      -- button zones in favour of "click with N fingers" behaviour. Turn it
      -- off so pressing the pad's lower area works like real buttons:
      -- press = left click, lower-right = right click.
      clickfinger_behavior = false,
    },
  },
})

-- repeat_rate 40, numlock_by_default, touchpad scroll_factor 0.4, and the
-- Alacritty/kitty/foot/ghostty touchpad scroll rules all match Omarchy 4
-- defaults now, so they no longer need to be repeated here.
