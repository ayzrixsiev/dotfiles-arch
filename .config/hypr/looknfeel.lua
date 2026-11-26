-- Change the default Omarchy look'n'feel.

-- Omarchy 3 shipped blur and window shadows on by default; Omarchy 4 turned
-- both off. Those two are what made moving, opening and closing windows read
-- as smooth here, so put them back with the Omarchy 3 values.
hl.config({
  decoration = {
    shadow = {
      enabled = true,
      range = 2,
      render_power = 3,
      color = "rgba(1a1a1aee)",
    },

    blur = {
      enabled = true,
      size = 2,
      passes = 2,
      special = true,
      brightness = 0.60,
      contrast = 0.75,
    },
  },
})

-- Do task popup: slide down out of the top bar instead of fading in place.
hl.layer_rule({ match = { namespace = "^do$" }, animation = "slide top" })

-- Opt another application in to Omarchy's standard transparency.
-- Find its class with: hyprctl clients
-- o.transparent_window("my-app")
-- o.transparent_window("my-app", "0.9 0.85") -- Custom active/inactive opacity.
