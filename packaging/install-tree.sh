#!/bin/sh
# Stage the same files for each native package. Never install to the live root.
set -eu
pkg="${1:?Usage: install-tree.sh DESTDIR}"
mkdir -p -- "$pkg"
pkg=$(cd "$pkg" && pwd -P)
if [ "$pkg" = / ] || [ -e "$pkg/usr" ] || [ -L "$pkg/usr" ]; then
    echo "Use a fresh staging directory." >&2
    exit 1
fi
cd "$(dirname "$0")/.."
umask 022
app="$pkg/usr/share/linxamp"
doc="$pkg/usr/share/doc/linxamp"
icons="$pkg/usr/share/icons/hicolor/scalable/apps"
entry="$pkg/usr/share/applications/linxamp.desktop"
mkdir -p "$pkg/usr/bin" "$doc" "$icons" "$app/icons" "$(dirname "$entry")"

# Never package the checkout, local catalogs, test fixtures or binary plugins.
install -m 644 association_dialog.py file_associations.py batch_tags.py tag_dialog.py \
    album_browser.py album_playback.py audio_preferences.py file_actions.py global_keys.py keyboard_navigation.py \
    library_meta.py library_options.py library_translations.py podcast_dialog.py podcast_translations.py \
    podcasts.py portable.py portable_dialog.py video_tools.py wal.py \
    audio_output.py batch_conversion.py conversion_dialog.py gain_scan.py gain_dialog.py \
    classic.py classic_panels.py columns.py conversion.py desktop.py dialogs.py \
    eq_dialog.py equalizer.py gnome_click.py jump.py languages.py launcher.py linux_session.py \
    library.py linxamp.py linuxwinamp.py profiles.py listening.py media.py panel_layout.py playback_order.py player.py playlists.py \
    modern.py modern_art.py modern_avs.py modern_controls.py modern_covers.py modern_effects.py modern_eq.py modern_lcd.py \
    modern_library.py modern_menus.py modern_milk.py modern_playlist.py modern_presets.py modern_render.py \
    modern_shade.py modern_space.py modern_vis.py modern_tools.py modern_station.py \
    playlist_editor.py playlist_review.py playlist_folder.py request_dialog.py request_files.py \
    radio.py replaygain.py skin.py skin_manager.py skin_render.py smart.py smart_dialog.py state.py tag_editor.py themes.py \
    linux_plugins.py device_tools.py appearance_tools.py network_tools.py music_tools.py sound_tools.py maintenance.py portable_update.py startup_updates.py tray.py ui_graphics.py watch_dialog.py watched.py widgets.py linxamp.svg demo.mp3 "$app/"
install -d "$app/gnome"
install -m 644 gnome/metadata.json gnome/extension.js "$app/gnome/"
install -m 644 icons/*.svg icons/LICENSE "$app/icons/"
for sheet in modern_art/LICENSE modern_art/README.md modern_art/colors.json; do
    install -D -m 644 "$sheet" "$app/$sheet"
done
for sheet in modern_art/*/*.png modern_art/window/menu/*.png; do
    install -D -m 644 "$sheet" "$app/$sheet"
done
install -m 644 linxamp.svg "$icons/linxamp-bolt.svg"
install -m 644 linxamp.svg "$icons/linxamp.svg"
install -m 644 README.md README.ro.md "$doc/"
mkdir -p "$doc/docs/winamp" "$doc/packaging/portable"
install -m 644 docs/winamp/candidate.md docs/winamp/candidate.ro.md docs/winamp/plugins.md "$doc/docs/winamp/"
install -m 644 packaging/portable/README.md "$doc/packaging/portable/"
cat >"$pkg/usr/bin/linxamp" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 -B /usr/share/linxamp/linxamp.py "$@"
EOF
chmod 755 "$pkg/usr/bin/linxamp"
# Preserve commands, saved demo paths and user-enabled GNOME extension links.
ln -s linxamp "$pkg/usr/bin/linuxwinamp"
old="$pkg/usr/share/linuxwinamp"
mkdir -p "$old"
for item in demo.mp3 linuxwinamp.py; do
    ln -s "../linxamp/$item" "$old/$item"
done
# dpkg preserves an existing directory on a directory-to-symlink transition.
mkdir -p "$old/gnome"
for item in extension.js metadata.json; do
    ln -s "../../linxamp/gnome/$item" "$old/gnome/$item"
done
ln -s linxamp.svg "$icons/linuxwinamp.svg"
ln -s linxamp-bolt.svg "$icons/linuxwinamp-bolt.svg"
python3 -B launcher.py /usr/bin/linxamp >"$entry"
legacy="$pkg/usr/share/applications/linuxwinamp.desktop"
python3 -B -c 'from launcher import desktop_entry; print(desktop_entry("/usr/bin/linxamp", legacy=True), end="")' >"$legacy"
desktop-file-validate "$entry" "$legacy"
python3 -m compileall -q -b "$app"
find "$app" -name '*.pyc' -delete
