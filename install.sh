#!/bin/sh
# Install the launcher for this checkout, for the current desktop user.
set -eu
cd "$(dirname "$0")"
root="$(pwd -P)"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/scalable/apps"
bin="$HOME/.local/bin"
mime_types=$(/usr/bin/python3 -c 'import unda, desktop; print(";".join(desktop.MIME_TYPES))')
mkdir -p "$apps" "$icons" "$bin"
install -m 644 unda.svg "$icons/unda.svg"
chmod +x unda.py
ln -sfn "$root/unda.py" "$bin/unda"
cat > "$apps/unda.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Unda
GenericName=Media Player
GenericName[ro]=Player multimedia
Comment=Play music, videos and radio
Comment[ro]=Ascultă muzică, urmărește videoclipuri și redă posturi radio
Exec="$root/unda.py" %U
Icon=unda
Terminal=false
StartupWMClass=unda
Categories=AudioVideo;Audio;Player;
MimeType=$mime_types;
Keywords=Music;Video;Radio;Playlist;Equalizer;
EOF
desktop-file-validate "$apps/unda.desktop"
update-desktop-database "$apps"
