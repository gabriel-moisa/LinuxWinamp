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
    --check|--dry-run|--status|--use-system|-h|--help) exit 0 ;;
esac
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/scalable/apps"
bin="$HOME/.local/bin"
if [ -L "$apps/linuxwinamp.desktop" ]; then
    echo "Preserving a linked desktop entry. Check ./install.sh --status." >&2
    exit 1
fi
if [ -e "$bin/linuxwinamp" ] || [ -L "$bin/linuxwinamp" ]; then
    case "$(readlink "$bin/linuxwinamp" || :)" in
        */linuxwinamp.py|/usr/bin/linuxwinamp) ;;
        *) echo "Preserving unrelated command at $bin/linuxwinamp" >&2; exit 1 ;;
    esac
fi
mkdir -p "$apps" "$icons" "$bin"
install -m 644 linuxwinamp.svg "$icons/linuxwinamp.svg"
# A new theme name also refreshes pinned launchers in long-running shells.
install -m 644 linuxwinamp.svg "$icons/linuxwinamp-bolt.svg"
chmod +x linuxwinamp.py
ln -sfn "$root/linuxwinamp.py" "$bin/linuxwinamp"
if [ ! -e "$bin/lw" ] && [ ! -L "$bin/lw" ]; then
    ln -s "$root/linuxwinamp.py" "$bin/lw"
else
    case "$(readlink "$bin/lw" || :)" in
        */linuxwinamp.py|/usr/bin/linuxwinamp) ln -sfn "$root/linuxwinamp.py" "$bin/lw" ;;
    esac
fi
# Update only launchers created by this checkout.
case "$(readlink "$bin/unda" || :)" in
    "$root/unda.py"|/usr/bin/linuxwinamp) ln -sfn "$root/linuxwinamp.py" "$bin/unda" ;;
esac
/usr/bin/python3 launcher.py "$root/linuxwinamp.py" > "$apps/linuxwinamp.desktop"
desktop-file-validate "$apps/linuxwinamp.desktop"
if [ -f "$apps/unda.desktop" ] && grep -Fqx "Exec=\"$root/unda.py\" %U" "$apps/unda.desktop"; then
    rm -f "$apps/unda.desktop"
fi
update-desktop-database "$apps"
