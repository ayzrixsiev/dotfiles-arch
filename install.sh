#!/bin/bash

# Set up a fresh Omarchy 4 machine from these dotfiles.
#
#   ./install.sh          configs, theme, wallpapers, bar, Do popup, VS Code
#   ./install.sh --apps   the same, plus the apps in packages/apps.txt
#
# Safe to run again. Any file it would change is first copied to
# ~/.local/state/dotfiles-backup/<timestamp>/.

set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

THEME="Minimalistic Omarchy"
BACKUP="$HOME/.local/state/dotfiles-backup/$(date +%Y%m%d-%H%M%S)"
with_apps=false
warnings=()

case "${1:-}" in
"") ;;
--apps) with_apps=true ;;
-h | --help)
  sed -n '3,9s/^# \{0,1\}//p' "$0"
  exit 0
  ;;
*)
  echo "Unknown option: $1 (try --help)" >&2
  exit 1
  ;;
esac

step() { printf '\n==> %s\n' "$1"; }
warn() {
  warnings+=("$1")
  echo "  ! $1" >&2
}

if ((EUID == 0)); then
  echo "Run this as your normal user, not root. It asks for sudo when needed." >&2
  exit 1
fi

if ! command -v omarchy >/dev/null || [[ ! -d /usr/share/omarchy ]]; then
  echo "This needs Omarchy 4 or newer. Install it first: https://omarchy.org" >&2
  exit 1
fi

# install_file <file in repo> <destination>
install_file() {
  local src="$1" dest="$2"

  if [[ -e $dest || -L $dest ]]; then
    if [[ -L $src && -L $dest ]]; then
      [[ $(readlink "$src") != "$(readlink "$dest")" ]] || return 0
    elif [[ ! -L $src && ! -L $dest ]] && cmp -s "$src" "$dest"; then
      return 0
    fi
    mkdir -p "$BACKUP/$(dirname "${dest#"$HOME"/}")"
    cp -a "$dest" "$BACKUP/${dest#"$HOME"/}"
  fi

  mkdir -p "$(dirname "$dest")"
  cp -a --remove-destination "$src" "$dest"
}

# monitors.lua names this laptop's panel and mirrors external displays to it,
# so on different hardware it would be wrong. Omarchy's own default stays.
has_my_panel() {
  hyprctl monitors all -j 2>/dev/null |
    jq -e 'any(.[]; .name == "eDP-1" and any(.availableModes[]; startswith("1920x1080@144")))' >/dev/null
}

step "Installing packages"
omarchy pkg add gtk4 gtk4-layer-shell python-gobject visual-studio-code-bin ||
  warn "Some required packages did not install (needed by the Do popup and VS Code)"

if [[ $with_apps == true ]]; then
  mapfile -t apps <packages/apps.txt
  for app in "${apps[@]}"; do
    [[ -n $app ]] || continue
    omarchy pkg add "$app" || warn "Could not install $app"
  done
fi

step "Copying configs"
while IFS= read -r -d '' file; do
  if [[ $file == .config/hypr/monitors.lua ]] && ! has_my_panel; then
    warn "Skipped monitors.lua: this screen is not the 1920x1080@144 laptop panel it was written for"
    continue
  fi
  install_file "$file" "$HOME/$file"
done < <(find .config \( -type f -o -type l \) -print0)

while IFS= read -r -d '' file; do
  install_file "$file" "$HOME/${file#home/}"
done < <(find home \( -type f -o -type l \) -not -path '*/__pycache__/*' -print0)

chmod 600 "$HOME/.config/omarchy/shell.json"
chmod +x "$HOME/.local/bin/do" "$HOME/.config/omarchy/bar/scripts/"*

step "Installing VS Code extensions"
if command -v code >/dev/null; then
  installed=$(code --list-extensions 2>/dev/null || true)
  while IFS= read -r extension; do
    [[ -n $extension ]] || continue
    grep -Fixq "$extension" <<<"$installed" && continue
    code --install-extension "$extension" </dev/null >/dev/null 2>&1 ||
      warn "Could not install VS Code extension $extension"
  done <packages/vscode-extensions.txt
  omarchy default editor code >/dev/null 2>&1 || warn "Could not make VS Code the default editor"
else
  warn "VS Code is missing, so its extensions were skipped"
fi

step "Applying preferences and theme"
omarchy toggle screensaver-off on || warn "Could not turn the screensaver off"
omarchy toggle suspend-off on || warn "Could not hide Suspend from the system menu"

# The shell must know the bar plugins before it draws the new layout.
omarchy restart shell || warn "Could not restart the Omarchy shell; log out and back in"
omarchy theme set "$THEME" || warn "Could not apply the theme; run: omarchy theme set \"$THEME\""

if hyprctl reload >/dev/null 2>&1; then
  errors=$(hyprctl configerrors 2>/dev/null || true)
  [[ -z ${errors//[[:space:]]/} ]] || warn "Hyprland reports config errors: $errors"
  "$HOME/.local/bin/do" --daemon >/dev/null 2>&1 </dev/null &
  disown
fi

step "Done"
[[ -d $BACKUP ]] && echo "Files that were replaced are saved in $BACKUP"
if ((${#warnings[@]} > 0)); then
  echo "Needs a look:"
  printf '  - %s\n' "${warnings[@]}"
fi
echo "Log out and back in once so everything starts fresh."
echo "Set your weather city with: omarchy weather location --set <city>"
