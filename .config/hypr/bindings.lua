-- Keep only your personal keybinding overrides here. Add new bindings or
-- unbind defaults before replacing them.
--
-- See current bindings and descriptions:
--   omarchy menu keybindings --print

-- Do — task capture popup. The launcher pokes the resident process over D-Bus
-- (started in autostart.lua), so this opens instantly.
o.bind("SUPER + D", "Tasks", "~/.local/bin/do")

-- btop. Omarchy 4 already binds Activity to SUPER + CTRL + T; this keeps the
-- SUPER + SHIFT + T you were used to as well.
o.bind("SUPER + SHIFT + T", "Activity", { tui = "btop" })

-- Typora on SUPER + SHIFT + W, as it was before. Omarchy 4 binds that key to
-- Omawrite, and typora isn't installed on this machine, so it's left off. To
-- restore it, install typora and uncomment:
-- hl.unbind("SUPER + SHIFT + W")
-- o.bind("SUPER + SHIFT + W", "Typora", { launch = "typora --enable-wayland-ime" })

-- Everything else that used to live here is now an Omarchy 4 default:
--   * the terminal / browser / file manager / editor bindings
--   * every web app binding (ChatGPT, Grok, Calendar, Email, YouTube,
--     WhatsApp, Google Messages, Google Photos, X, X Post)
--   * Spotify, cliamp, lazydocker, Signal, Obsidian, 1Password
--   * SUPER + C/V/X universal copy/paste/cut — Omarchy 4 ships a better
--     version that detects terminals, so the old Hyprland 0.55 sendshortcut
--     workaround is no longer needed.
