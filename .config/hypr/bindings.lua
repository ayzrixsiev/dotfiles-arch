-- Keep only your personal keybinding overrides here. Add new bindings or
-- unbind defaults before replacing them.
--
-- See current bindings and descriptions:
--   omarchy menu keybindings --print

-- Do — task capture popup. The launcher pokes the resident process over D-Bus
-- (started in autostart.lua), so this opens instantly.
o.bind("SUPER + D", "Tasks", "~/.local/bin/do")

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
--
-- Note: an earlier workaround replaced SUPER + V with a wtype-based script
-- (~/.config/hypr/super-v-paste.sh) because Omarchy 4's default reportedly
-- didn't paste into Telegram. That override was removed on 2026-08-24 so the
-- built-in universal paste works again. If Telegram misbehaves, fix Telegram,
-- not this file.

-- SUPER + C/V/X on non-Latin layouts.
--
-- Omarchy's defaults call send_key_state with a keysym ("C", "V", "X"), which
-- Hyprland resolves against the *active* layout. With kb_layout "us,ru", the
-- Russian group has no Latin C/V/X keysyms, so every press raised:
--   Runtime error in lua: =[C]:-1: send_key_state: key not found
--
-- Sending raw keycodes instead is layout-independent -- code:54/55/53 are the
-- physical c/v/x keys, exactly what a real Ctrl+C would emit in either group.
-- Everything else below mirrors default/hypr/bindings/clipboard.lua.

local function send_shortcut_once(mods, key)
  return function()
    hl.dispatch(hl.dsp.send_key_state({ mods = mods, key = key, state = "down" }))

    hl.timer(function()
      hl.dispatch(hl.dsp.send_key_state({ mods = mods, key = key, state = "up" }))
    end, { timeout = 50, type = "oneshot" })
  end
end

local function active_window_is_terminal()
  local window = hl.get_active_window()
  if not window then
    return false
  end

  for _, tag in ipairs(window.tags or {}) do
    if tag:gsub("%*$", "") == "terminal" then
      return true
    end
  end

  return false
end

local function universal_clipboard_shortcut(default_mods, default_key, terminal_mods, terminal_key)
  return function()
    if active_window_is_terminal() then
      send_shortcut_once(terminal_mods, terminal_key)()
    else
      send_shortcut_once(default_mods, default_key)()
    end
  end
end

hl.unbind("SUPER + C")
hl.unbind("SUPER + V")
hl.unbind("SUPER + X")

o.bind("SUPER + C", "Universal copy", universal_clipboard_shortcut("CTRL", "code:54", "CTRL", "Insert"))
o.bind("SUPER + V", "Universal paste", universal_clipboard_shortcut("CTRL", "code:55", "SHIFT", "Insert"))
o.bind("SUPER + X", "Universal cut", send_shortcut_once("CTRL", "code:53"))
