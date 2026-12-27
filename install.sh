#!/bin/sh
# Install the launcher for this checkout, for the current desktop user.
set -eu
cd "$(dirname "$0")"
root="$(pwd -P)"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/scalable/apps"
bin="$HOME/.local/bin"
/usr/bin/python3 -c 'import unda, desktop'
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
MimeType=audio/mpeg;audio/flac;audio/ogg;audio/opus;audio/x-wav;audio/mp4;audio/aac;audio/x-ms-wma;audio/x-mod;audio/x-xm;audio/x-s3m;audio/x-it;audio/x-vorbis+ogg;audio/x-mpegurl;application/x-mpegurl;audio/x-scpls;application/xspf+xml;application/vnd.ms-wpl;audio/x-ms-asx;video/mp4;video/webm;video/x-matroska;video/x-msvideo;video/quicktime;video/x-ms-wmv;video/mpeg;video/mp2t;
Keywords=Music;Video;Radio;Playlist;Equalizer;
EOF
desktop-file-validate "$apps/unda.desktop"
update-desktop-database "$apps"
