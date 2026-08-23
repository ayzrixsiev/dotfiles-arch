# Omarchy Dotfiles

Personal configuration for [Omarchy](https://omarchy.org/) 4 ("Quattro").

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

The pre-Quattro versions of these files are on the `pre-quattro` tag.

## Contents

| Path | Purpose |
| --- | --- |
| `.config/hypr/monitors.lua` | Built-in panel at 1920x1080@144, scale 1.2 (a 1600x900 logical desktop). |
| `.config/hypr/input.lua` | `us,ru` layouts on Alt+Shift, Caps Lock kept as Caps Lock, slower key repeat, natural scrolling. |
| `.config/hypr/bindings.lua` | `Super + D` for the Do popup, `Super + Shift + T` for btop. |
| `.config/hypr/looknfeel.lua` | Slide-down layer animation for the Do popup. |
| `.config/hypr/autostart.lua` | Keeps the Do popup resident. |
| `.config/hypr/xdph.conf` | Screen sharing: default picker, tokens allowed by default. |
| `.config/omarchy/shell.json` | Bar layout, plus the 10-minute screensaver / 12-minute lock idle timings. |
| `.config/omarchy/bar/scripts/cpu` | CPU usage module for the bar. |
| `.config/starship.toml` | Shell prompt. |
| `home/.bashrc` | Shell setup. |
| `home/.local/{bin,lib}/do` | The Do task popup (see below). |

Not tracked here, because Omarchy owns them and they are state rather than
config: the current theme, the weather location (`omarchy weather location
--set <city>`), and the toggle flags under `~/.local/state/omarchy/toggles/`.

## The bar

`shell.json` is canonical once it exists — the shell does **not** deep-merge it
with Omarchy's defaults, so new stock widgets in future releases will not appear
on their own. `omarchy bar defaults` resets to the shipped layout.

| Section | Widgets |
| --- | --- |
| Left | workspaces, tray, weather |
| Center | clock, indicators, keyboard layout, update badge |
| Right | bluetooth, network, CPU, battery (with percentage), Do |

`cpu` and `do` are custom command modules. `cpu` prints Waybar-style JSON from
`bar/scripts/cpu`; `do` is a static `✓` label with an `onClick`. Both are
plain entries in `bar.layout`, so they can be dragged around the bar like any
built-in widget.

The tray is invisible while nothing is in it — that is the widget's own
behavior, not a missing config.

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

Requires `gtk4`, `gtk4-layer-shell` and `python-gobject`; `install.sh` tells you
if any are missing.

## Installation

```bash
git clone https://github.com/ayzrixsiev/dotfiles-arch.git
cd dotfiles-arch
./install.sh
```

Then:

```bash
hyprctl reload        # Hyprland picks up ~/.config/hypr/*.lua
hyprctl configerrors  # should print nothing
```

The Omarchy shell hot-reloads `shell.json` on save, so the bar updates itself.
