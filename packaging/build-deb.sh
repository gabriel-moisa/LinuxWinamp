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
    echo "Debian version $version differs from LinxAmp $player_version." >&2
    exit 1
fi
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
pkg="$stage/package"
doc="$pkg/usr/share/doc/linxamp"
mkdir -p "$out" "$pkg/DEBIAN"
sh packaging/install-tree.sh "$pkg"
{
    printf '%s\n' 'LinxAmp' 'Source: https://github.com/gabriel-moisa/LinxAmp' \
        'No distribution license has been specified for the application.' '' 'Toolbar icons:'
    cat icons/LICENSE
    printf "\nWinamp Modern++ artwork and theme data (WACUP)\n"
    cat modern_art/LICENSE
} >"$doc/copyright"
{
    cat packaging/control
    printf 'Installed-Size: %s\n' "$(du -sk "$pkg/usr" | cut -f1)"
} >"$pkg/DEBIAN/control"
(cd "$pkg" && find usr -type f -print0 | sort -z | xargs -0 md5sum >DEBIAN/md5sums)
file="linxamp_${version}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$out/$file"
(cd "$out" && sha256sum "$file" > "$file.sha256")
sh packaging/legacy-update.sh "$PWD" "$out" "$file"
