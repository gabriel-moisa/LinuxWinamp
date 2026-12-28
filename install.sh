#!/bin/sh
# Install the launcher for this checkout, for the current desktop user.
set -eu
cd "$(dirname "$0")"
root="$(pwd -P)"
if [ ! -x /usr/bin/python3 ]; then
    echo "Install your distribution's Python 3.11 or newer first." >&2
    exit 1
fi
/usr/bin/python3 ./install_deps.py "$@"
case "${1:-}" in
    --check|--check-core|--dry-run|--status|--use-system|-h|--help) exit 0 ;;
esac
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/scalable/apps"
bin="$HOME/.local/bin"
previous=$(readlink "$bin/linuxwinamp" || :)
mkdir -p "$apps" "$icons" "$bin"
entry=$(mktemp "$apps/.linuxwinamp.XXXXXX.desktop")
trap 'rm -f -- "$entry"' EXIT
/usr/bin/python3 launcher.py "$root/linuxwinamp.py" > "$entry"
chmod 644 "$entry"
desktop-file-validate "$entry"
install -m 644 linuxwinamp.svg "$icons/linuxwinamp.svg"
# A new theme name also refreshes pinned launchers in long-running shells.
install -m 644 linuxwinamp.svg "$icons/linuxwinamp-bolt.svg"
chmod +x linuxwinamp.py
ln -sfn "$root/linuxwinamp.py" "$bin/linuxwinamp"
if [ ! -e "$bin/lw" ] && [ ! -L "$bin/lw" ]; then
    ln -s "$root/linuxwinamp.py" "$bin/lw"
else
    target=$(readlink "$bin/lw" || :)
    if [ "$target" = /usr/bin/linuxwinamp ] || { [ -n "$target" ] && [ "$target" = "$previous" ]; }; then
        ln -sfn "$root/linuxwinamp.py" "$bin/lw"
    fi
fi
# Update only launchers created by this checkout.
case "$(readlink "$bin/unda" || :)" in
    "$root/unda.py"|/usr/bin/linuxwinamp) ln -sfn "$root/linuxwinamp.py" "$bin/unda" ;;
esac
mv -fT "$entry" "$apps/linuxwinamp.desktop"
if [ -f "$apps/unda.desktop" ] && grep -Fqx "Exec=\"$root/unda.py\" %U" "$apps/unda.desktop"; then
    rm -f "$apps/unda.desktop"
fi
update-desktop-database "$apps"
