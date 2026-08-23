#!/bin/bash

# Install script for Omarchy 4 (Quattro) dotfiles.
# Copies the configuration files to their appropriate locations.

set -e

echo "Installing Omarchy dotfiles..."

# Copy .config files
if [ -d ".config" ]; then
    mkdir -p ~/.config
    cp -a .config/. ~/.config/
    chmod +x ~/.config/omarchy/bar/scripts/* 2>/dev/null || true
    # The shell reads shell.json on save; keep it private like Omarchy writes it.
    chmod 600 ~/.config/omarchy/shell.json 2>/dev/null || true
    echo "Copied .config files"
fi

# Copy home files. Uses "home/." rather than "home/*" so dotfiles and the
# .local tree (which carries the Do task manager) come along too.
if [ -d "home" ]; then
    cp -a home/. ~/
    chmod +x ~/.local/bin/do
    echo "Copied home files"
fi

# Do (task popup) needs GTK4 + the layer-shell binding to draw itself as an
# overlay. Warn rather than install, since that needs sudo.
missing=()
for pkg in gtk4 gtk4-layer-shell python-gobject; do
    pacman -Q "$pkg" &>/dev/null || missing+=("$pkg")
done
if [ ${#missing[@]} -gt 0 ]; then
    echo
    echo "Do (Super + D) needs these packages: ${missing[*]}"
    echo "  sudo pacman -S --needed ${missing[*]}"
fi

# Weather location is state, not config, so it lives outside this repo.
if ! omarchy weather location >/dev/null 2>&1; then
    echo
    echo "Set your weather location with: omarchy weather location --set <city>"
fi

echo
echo "Dotfiles installed."
echo "Apply them with:"
echo "  hyprctl reload      # Hyprland picks up ~/.config/hypr/*.lua"
echo "  hyprctl configerrors  # should print nothing"
echo "The Omarchy shell hot-reloads shell.json on save, so the bar updates itself."
