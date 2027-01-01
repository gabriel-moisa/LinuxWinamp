#!/bin/bash
# Export the tested portable payload to a local Flatpak repository.
set -euo pipefail
cd "$(dirname "$0")/../.."
d=$(realpath "${1:-.build/portable}")
version=$(python3 -B -c 'from launcher import VERSION;print(VERSION)')
id=io.github.gabriel_moisa.LinxAmp
stage=$(mktemp -d "$d/flatpak.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
img=LinxAmp-$version-x86_64.AppImage
(cd "$d/dist" && sha256sum -c "$img.sha256")
mkdir -p "$stage"/{files/bin,files/share/{applications,icons/hicolor/scalable/apps,metainfo},export}
unsquashfs -quiet -processors 4 -o "$(stat -c %s "$d/runtime-x86_64")" -d "$stage/files/player" "$d/dist/$img"
cp packaging/portable/metadata "$stage/"
cd "$stage"
printf '%s\n' '#!/bin/sh' 'exec /app/player/AppRun "$@"' >files/bin/linxamp
chmod 755 files/bin/linxamp
sed "s/^Icon=.*/Icon=$id/;s/^Exec=.*/Exec=linxamp %U/" files/player/linxamp.desktop >"files/share/applications/$id.desktop"
cp files/player/linxamp.svg "files/share/icons/hicolor/scalable/apps/$id.svg"
cp "$OLDPWD/packaging/portable/$id.metainfo.xml" files/share/metainfo/
rmdir export
flatpak build-finish --command=linxamp .
flatpak build-export "$d/repo" . stable
file="LinxAmp-$version-x86_64.flatpak"
flatpak build-bundle "$d/repo" "$d/dist/$file" "$id" stable
(cd "$d/dist" && sha256sum "$file" > "$file.sha256")
