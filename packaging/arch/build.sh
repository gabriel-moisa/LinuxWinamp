#!/bin/sh
# Build this checkout with makepkg without installing packages or fetching code.
set -eu
umask 022
if [ "$#" -gt 1 ]; then
    echo "Usage: $0 [output-directory]" >&2
    exit 2
fi
if ! command -v makepkg >/dev/null 2>&1; then
    echo "Building on Arch or CachyOS requires makepkg and base-devel." >&2
    exit 1
fi

checkout=$(cd "$(dirname "$0")/../.." && pwd -P)
out=${1:-"$checkout/.build/release"}
mkdir -p -- "$out"
out=$(cd "$out" && pwd -P)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cp "$checkout/packaging/arch/PKGBUILD" "$work/"
cd "$work"
export LINXAMP_SOURCE="$checkout" BUILDDIR="$PWD" PKGDEST="$PWD"
export PKGEXT=.pkg.tar.zst
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(stat -c %Y "$checkout/launcher.py")}"
makepkg
set -- linxamp-*-any.pkg.tar.zst
if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
    echo "Expected one LinxAmp package." >&2
    exit 1
fi
sha256sum "$1" > "$1.sha256"
install -m 644 "$1" "$1.sha256" "$out/"
printf '%s\n' "$out/$1"
sh "$checkout/packaging/legacy-update.sh" "$checkout" "$out" "$1"
