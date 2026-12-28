# Omarchy Dotfiles

Personal configuration for [Omarchy](https://omarchy.org/) 4 ("Quattro"). One
script turns a fresh Omarchy install into my setup.

## Set up a new machine

1. Install Omarchy, log in, and connect to the internet.
2. Bring it up to date, then reboot if it asks you to:

   ```bash
   omarchy update
   ```

3. Open a terminal and run:

   ```bash
   git clone https://github.com/ayzrixsiev/dotfiles-arch.git
   cd dotfiles-arch
   ./install.sh
   ```

   Type your password when `sudo` asks for it. To install my everyday apps and
   dev tools too, run `./install.sh --apps` instead.

4. Log out and back in.
5. Set the weather city:

   ```bash
   omarchy weather location --set <city>
   ```

### What the script does

1. Installs what the setup needs: VS Code and the Do popup's libraries. With
   `--apps`, also everything in `packages/apps.txt`.
2. Copies `.config/` to `~/.config/` and `home/` to `~/`. Any file it would
   change is first saved to `~/.local/state/dotfiles-backup/<timestamp>/`.
3. Installs the VS Code extensions in `packages/vscode-extensions.txt` and makes
   VS Code the default editor.
4. Turns the screensaver off and hides Suspend from the system menu.
5. Applies the Minimalistic Omarchy theme and reloads the bar and Hyprland.

It ends with a list of anything that needs a look, and it is safe to run again.

`monitors.lua` is written for one laptop (built-in 1920x1080 panel at 144 Hz), so
the script skips it on any other screen and leaves Omarchy's default in place.

### What you still do by hand

Sign in to your apps, and set your Git name and email if the Omarchy installer
didn't. Accounts, passwords, SSH keys and Do tasks are never stored here.

### Undo

Copy files back from the backup folder:

```bash
cp -a ~/.local/state/dotfiles-backup/<timestamp>/. ~/
```

## Overview

Omarchy ships its defaults in `/usr/share/omarchy/` and loads your files from
`~/.config/` *after* them, so everything here is an override rather than a
copy. That means these files stay small, and Omarchy is free to improve its
own defaults without stomping on yours.

Two things changed shape in Omarchy 4, and this repo follows them:

- Hyprland is configured in **Lua** (`~/.config/hypr/*.lua`), not `.conf`.
- Waybar, mako, walker, hyprlock and hypridle are gone, replaced by the
  **Omarchy shell** — one Quickshell process configured through a single
  `~/.config/omarchy/shell.json`.

## Contents

| Path | Purpose |
| --- | --- |
| `install.sh` | The setup script. |
| `packages/apps.txt` | Apps installed by `--apps`, one per line. |
| `packages/vscode-extensions.txt` | VS Code extensions, one per line. |
| `.config/omarchy/themes/minimalistic-omarchy/` | The theme and its wallpapers. |
| `.config/omarchy/themed/shell.toml.tpl` | Shell color template: accent-colored selection in menus. |
| `.config/omarchy/shell.json` | Bar layout and widgets, plus idle timings (12-minute lock). |
| `.config/omarchy/shell.toml` | Machine-level shell overrides (bar height). |
| `.config/omarchy/plugins/ayzrixsiev.*/` | The bar and its customized widgets. |
| `.config/omarchy/bar/scripts/cpu` | CPU usage module, not in the current layout. |
| `.config/hypr/monitors.lua` | Built-in panel at 1920x1080@144, scale 1; external displays mirror it. |
| `.config/hypr/input.lua` | `us,ru` layouts on Alt+Shift, Caps Lock kept as Caps Lock, slower key repeat, natural scrolling. |
| `.config/hypr/bindings.lua` | `Super + D` for the Do popup, copy/paste keys that work in the Russian layout. |
| `.config/hypr/looknfeel.lua` | Blur and shadows, slide-down animation for the Do popup. |
| `.config/hypr/autostart.lua` | Keeps the Do popup resident. |
| `.config/hypr/xdph.conf` | Screen sharing: default picker, tokens allowed by default. |
| `.config/Code/User/` | VS Code settings and keybindings. |
| `.config/starship.toml` | Shell prompt. |
| `home/.local/share/icons/Adwaita/` | Links that give Telegram's tray icon its solid plane instead of a thin outline. |
| `home/.bashrc` | Shell setup. |
| `home/.local/{bin,lib}/do` | The Do task popup (see below). |

## The theme

Minimalistic Omarchy is a near-black theme with a cyan accent, using the colors
from [Hermarchy](https://github.com/archer-clawbot/omarchy-hermarchy-theme), with
its own wallpapers and One Dark Pro Night Flat in VS Code. It lives in
`~/.config/omarchy/themes/`, so Omarchy updates don't touch it.

`Super + Ctrl + Space` opens the wallpaper picker. To add a wallpaper, drop it in
`~/.config/omarchy/backgrounds/minimalistic-omarchy/`.

## The bar

A transparent bar with no backgrounds behind the modules, so icons and text float
on the wallpaper. It is built on Omarchy 4's Quickshell bar, so the popup panels
stay: clicking wifi, bluetooth or battery opens a real panel, and the clock opens
a month calendar. For rounded pills behind each module, set `pillsEnabled: true`
in `ayzrixsiev.bar/Bar.qml`.

| Section | Modules |
| --- | --- |
| Left | Do · workspaces |
| Center | clock |
| Right | tray · bluetooth · network · agents · battery |

`shell.json` is canonical once it exists — the shell does **not** deep-merge it
with Omarchy's defaults, so new stock widgets in future releases will not appear
on their own. `omarchy bar defaults` resets to the shipped layout.

The widgets are clones of Omarchy's own, so a large Omarchy update can break
them. If the bar misbehaves, compare them with
`/usr/share/omarchy/shell/plugins/`.

## Do — task popup

A single-file GTK4 task list that drops out of the top-right corner of the bar.
It draws itself as a `wlr-layer-shell` overlay, so it never tiles and never
takes a workspace.

| File | Purpose |
| --- | --- |
| `home/.local/bin/do` | Launcher. Toggles the popup over D-Bus; starts it on demand. `todo` is an alias symlink. |
| `home/.local/lib/do/do.py` | The application itself. |
| `home/.local/lib/do/style.css` | Its dark theme. |
| `.config/hypr/bindings.lua` | `Super + D` opens it. |
| `.config/hypr/autostart.lua` | Keeps it resident, so opening is instant. |
| `.config/hypr/looknfeel.lua` | Makes it slide down out of the bar. |
| `.config/omarchy/shell.json` | The ✓ button in the bar. |

Usage:

```bash
do              # toggle the popup
do show | hide  # explicit
do --daemon     # start resident, stay hidden (what Hyprland autostart runs)
do --quit       # stop the resident process
```

Inside the popup: type and press `Enter` to add, `↑`/`↓` to move, `Space` to
complete, `Enter` to rename, `Delete` to remove, `Esc` to close.

Tasks are stored as JSON in `~/.local/share/do/tasks.json` — that is your own
data, so it lives outside this repository and is never overwritten by the
install script.

Requires `gtk4`, `gtk4-layer-shell` and `python-gobject`; `install.sh` installs
them.
