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
    --check|--dry-run|-h|--help) exit 0 ;;
esac
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/scalable/apps"
bin="$HOME/.local/bin"
mime_types=$(/usr/bin/python3 -c 'import linuxwinamp, desktop; print(";".join(desktop.MIME_TYPES))')
mkdir -p "$apps" "$icons" "$bin"
install -m 644 linuxwinamp.svg "$icons/linuxwinamp.svg"
# A new theme name also refreshes pinned launchers in long-running shells.
install -m 644 linuxwinamp.svg "$icons/linuxwinamp-bolt.svg"
chmod +x linuxwinamp.py
ln -sfn "$root/linuxwinamp.py" "$bin/linuxwinamp"
ln -sfn "$root/linuxwinamp.py" "$bin/lw"
# Update only launchers created by this checkout.
if [ "$(readlink "$bin/unda" || :)" = "$root/unda.py" ]; then
    ln -sfn "$root/linuxwinamp.py" "$bin/unda"
fi
cat > "$apps/linuxwinamp.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=LinuxWinamp
GenericName=Media Player
GenericName[ro]=Player multimedia
Comment=Play music, videos and radio
Comment[ro]=Ascultă muzică, urmărește videoclipuri și redă posturi radio
Exec="$root/linuxwinamp.py" %U
Icon=linuxwinamp-bolt
Terminal=false
StartupWMClass=linuxwinamp
Categories=AudioVideo;Audio;Player;
MimeType=$mime_types;
Keywords=LinuxWinamp;Music;Video;Radio;Playlist;Equalizer;
EOF
desktop-file-validate "$apps/linuxwinamp.desktop"
if [ -f "$apps/unda.desktop" ] && grep -Fqx "Exec=\"$root/unda.py\" %U" "$apps/unda.desktop"; then
    rm -f "$apps/unda.desktop"
fi
update-desktop-database "$apps"
