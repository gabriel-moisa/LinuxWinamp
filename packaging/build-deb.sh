#!/bin/sh
# Build from a source checkout without sudo or an installed desktop session.
set -eu
cd "$(dirname "$0")/.."
umask 022
export LC_ALL=C
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || stat -c %Y packaging/control)}"
out="${1:-.build/release}"
version=$(awk '/^Version:/{print $2}' packaging/control)
player_version=$(python3 -B -c 'from launcher import VERSION; print(VERSION)')
if [ "$version" != "$player_version" ]; then
    echo "Debian version $version differs from LinuxWinamp $player_version." >&2
    exit 1
fi
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
pkg="$stage/package"
app="$pkg/usr/share/linuxwinamp"
doc="$pkg/usr/share/doc/linuxwinamp"
icons="$pkg/usr/share/icons/hicolor/scalable/apps"
entry="$pkg/usr/share/applications/linuxwinamp.desktop"
mkdir -p "$out" "$pkg/DEBIAN" "$pkg/usr/bin" "$doc" "$icons" "$app/icons" "$(dirname "$entry")"

# Never package the checkout, local catalogs, test fixtures or binary plugins.
install -m 644 association_dialog.py file_associations.py batch_tags.py tag_dialog.py \
    classic.py classic_panels.py columns.py conversion.py desktop.py dialogs.py \
    eq_dialog.py equalizer.py gnome_click.py jump.py languages.py launcher.py linux_session.py \
    library.py linuxwinamp.py listening.py media.py panel_layout.py playback_order.py player.py playlists.py \
    modern.py modern_art.py modern_avs.py modern_controls.py modern_covers.py modern_eq.py modern_lcd.py \
    modern_library.py modern_menus.py modern_milk.py modern_playlist.py modern_presets.py \
    modern_shade.py modern_vis.py modern_tools.py modern_station.py \
    playlist_editor.py playlist_review.py request_dialog.py \
    radio.py replaygain.py skin.py skin_manager.py skin_render.py smart.py smart_dialog.py state.py tag_editor.py themes.py \
    tray.py ui_graphics.py watch_dialog.py watched.py widgets.py linuxwinamp.svg demo.mp3 "$app/"
install -d "$app/gnome"
install -m 644 gnome/metadata.json gnome/extension.js "$app/gnome/"
install -m 644 icons/*.svg icons/LICENSE "$app/icons/"
for sheet in modern_art/LICENSE modern_art/README.md modern_art/colors.json; do
    install -D -m 644 "$sheet" "$app/$sheet"
done
for sheet in modern_art/*/*.png modern_art/window/menu/*.png; do
    install -D -m 644 "$sheet" "$app/$sheet"
done
install -m 644 linuxwinamp.svg "$icons/linuxwinamp-bolt.svg"
install -m 644 linuxwinamp.svg "$icons/linuxwinamp.svg"
install -m 644 README.md README.ro.md "$doc/"
{
    printf '%s\n' 'LinuxWinamp' 'Source: https://github.com/gabriel-moisa/LinuxWinamp' \
        'No distribution license has been specified for the application.' '' 'Toolbar icons:'
    cat icons/LICENSE
    printf "\nWinamp Modern++ artwork and theme data (WACUP)\n"
    cat modern_art/LICENSE
} >"$doc/copyright"
cat >"$pkg/usr/bin/linuxwinamp" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 -B /usr/share/linuxwinamp/linuxwinamp.py "$@"
EOF
chmod 755 "$pkg/usr/bin/linuxwinamp"
python3 launcher.py /usr/bin/linuxwinamp >"$entry"
desktop-file-validate "$entry"
python3 -m compileall -q -b "$app"
find "$app" -name '*.pyc' -delete
{
    cat packaging/control
    printf 'Installed-Size: %s\n' "$(du -sk "$pkg/usr" | cut -f1)"
} >"$pkg/DEBIAN/control"
(cd "$pkg" && find usr -type f -print0 | sort -z | xargs -0 md5sum >DEBIAN/md5sums)
file="linuxwinamp_${version}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$out/$file"
(cd "$out" && sha256sum "$file" > "$file.sha256")
