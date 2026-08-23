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
| `.config/omarchy/shell.json` | Bar layout and widgets, plus the 10-minute screensaver / 12-minute lock idle timings. |
| `.config/omarchy/bar/scripts/cpu` | CPU usage module for the bar. |
| `.config/omarchy/shell.toml` | Machine-level shell overrides (bar height). |
| `.config/omarchy/plugins/ayzrixsiev.bar/` | The bar, cloned and given waybar-style pills. |
| `.config/omarchy/plugins/ayzrixsiev.indicators/` | The Work mode drawer. |
| `patches/` | The diffs against stock, for re-applying after Omarchy updates. |
| `.config/starship.toml` | Shell prompt. |
| `home/.bashrc` | Shell setup. |
| `home/.local/{bin,lib}/do` | The Do task popup (see below). |

Not tracked here, because Omarchy owns them and they are state rather than
config: the current theme, the weather location (`omarchy weather location
--set <city>`), and the toggle flags under `~/.local/state/omarchy/toggles/`.

## The bar

The waybar look — a transparent bar with every module on its own rounded pill —
rebuilt on Omarchy 4's Quickshell bar. Keeping the Omarchy bar rather than
reinstalling waybar means the popup panels stay: clicking wifi, bluetooth or
battery opens a real panel, and the clock opens a month calendar.

![The bar](bar.png)

| Section | Pills |
| --- | --- |
| Left | workspaces · Work mode · Do · tray |
| Center | clock only |
| Right | keyboard layout · bluetooth · network · CPU · battery |

`shell.json` is canonical once it exists — the shell does **not** deep-merge it
with Omarchy's defaults, so new stock widgets in future releases will not appear
on their own. `omarchy bar defaults` resets to the shipped layout.

`shell.toml` is a machine-level override that wins over whatever the current
theme ships and survives theme switches. It only raises the bar height so the
pills have room.

### Work mode

The coffee-cup pill. Hovering it slides out two switches — reminders and
notification silencing — dimmed until you turn one on, after which it stays
visible so the bar shows what is active. The cup itself lights up while
anything in there is on. Same drawer behavior as the tray chevron.

It is a clone of `omarchy.indicators` restricted to those two switches, with an
always-visible anchor added. Because the anchor is first in the row, its
position never shifts while the drawer opens beside it.

### Custom modules

`cpu` and `do` are command modules declared inline in `bar.layout`. `cpu` prints
Waybar-style JSON from `bar/scripts/cpu`, which diffs `/proc/stat` against the
previous poll instead of sleeping. `do` is a static `✓` label with an `onClick`,
so it runs no process at all. Both can be dragged around the bar like any
built-in widget.

The tray is invisible while nothing is in it — that is the widget's own
behavior, not a missing config.

### Keeping the bar across Omarchy updates

`.config/omarchy/plugins/ayzrixsiev.bar/` and `ayzrixsiev.indicators/` are
clones of Omarchy's own plugins, so they do **not** pick up upstream
improvements. Everything in them is stock except the diffs in `patches/`.

After an Omarchy release that changes the bar, re-clone and re-apply:

```bash
omarchy plugin clone omarchy.bar
omarchy plugin clone omarchy.indicators
cd ~/.config/omarchy/plugins/ayzrixsiev.bar     && patch -p1 < ~/Main/Projects/dotfiles-arch/patches/bar.patch
cd ~/.config/omarchy/plugins/ayzrixsiev.indicators && patch -p1 < ~/Main/Projects/dotfiles-arch/patches/indicators.patch
omarchy restart shell
```

Two upstream bugs the patches work around, worth re-checking each release:

- `omarchy plugin clone omarchy.bar` copies the whole bar directory, including
  `widgets/`, which re-registers every stock widget id a second time and breaks
  the bar. The clone must keep only `Bar.qml`, `BarModel.js` and `manifest.json`.
- A third-party bar is mounted through a `Loader`, which constructs the
  component before the host injects anything — so the stock `Bar.qml`'s
  `required property omarchyPath / barWidgetRegistry / barConfig` abort
  construction and the bar never loads. The patch makes those optional.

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
