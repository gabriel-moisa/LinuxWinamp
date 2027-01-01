#!/bin/bash
# Build locally on Ubuntu 26.04 amd64 with an isolated, empty dpkg status file.
set -euo pipefail
cd "$(dirname "$0")/../.."
d=$(realpath -m "${1:-.build/portable}")
mkdir -p "$d/runtime" "$d/dist"
version=$(python3 -B -c 'from launcher import VERSION;print(VERSION)')
if ! [[ -e "$d/runtime-x86_64" ]]; then
    curl -fLSso "$d/runtime-x86_64" https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
fi
(cd "$d" && echo '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  runtime-x86_64' | sha256sum -c -)
(
    cd "$d/runtime"
    : >status
    apt-get -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/ubuntu.sources -o Dir::Etc::sourceparts=- -o Dir::State::status="$PWD/status" -o Dir::Cache::archives="$PWD/" -o Debug::NoLocking=1 \
        --download-only --no-install-recommends -y install python3 python3-pyqt6 python3-pyqt6.qtsvg qt6-svg-plugins \
        python3-gi python3-dbus python3-mutagen gir1.2-gstreamer-1.0 qt6-qpa-plugins qt6-wayland libxcb-cursor0 \
        libxcb-keysyms1 gstreamer1.0-{plugins-base,plugins-good,plugins-bad,plugins-ugly,libav,x,alsa,pulseaudio} \
        ffmpeg hicolor-icon-theme gir1.2-dbusmenu-glib-0.4
)
stage=$(mktemp -d "$d/stage.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
app=$stage/AppDir
sh packaging/install-tree.sh "$app"
mkdir -p "$app/tools" "$app/runtime"
for f in "$d/runtime/"*.deb; do
    dpkg-deb --fsys-tarfile "$f" | tar -xf - -C "$app/runtime" --no-same-owner --wildcards \
        --exclude='*/share/man/*' --exclude='*/share/locale/*' --exclude='*/share/doc/*/changelog*' \
        --exclude='*/lib/systemd/*' --exclude='*/lib/udev/*' --exclude='*/sbin/*' --exclude='*/lib/modules/*' \
        --exclude='*/share/bash-completion/*' --exclude="./etc" --exclude="./var" --exclude="./run" --exclude="./boot"
done
install -m755 packaging/portable/AppRun "$app/"
install -m644 packaging/portable/fonts.conf "$app/"
for tool in ffmpeg ffprobe gst-plugin-scanner; do install -m755 packaging/portable/helper "$app/tools/$tool"; done
cp linxamp.svg "$app/"
python3 -B launcher.py linxamp | sed 's/Icon=linxamp-bolt/Icon=linxamp/' >"$app/linxamp.desktop"
ln -s linxamp.svg "$app/.DirIcon"
# Never include unrelated host commands in the application's PATH.
find "$app/runtime/usr/bin" -mindepth 1 -maxdepth 1 ! -name 'python3*' ! -name ffmpeg ! -name ffprobe -delete
"$app/AppRun" --version
"$app/tools/ffmpeg" -version >/dev/null
"$app/AppRun" --diagnostics
image="LinxAmp-$version-x86_64.AppImage"
cp "$d/runtime-x86_64" "$stage/$image"
mksquashfs "$app" "$stage/$image" -offset "$(stat -c %s "$d/runtime-x86_64")" -noappend -root-owned -no-progress -comp zstd -Xcompression-level 5 -processors 6
dd if="$d/runtime-x86_64" of="$stage/$image" conv=notrunc status=none
chmod 755 "$stage/$image"
"$stage/$image" --appimage-extract-and-run --version
mv "$stage/$image" "$d/dist/"
(cd "$d/dist" && sha256sum "$image" > "$image.sha256")
