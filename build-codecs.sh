#!/bin/bash
# Build the missing media plugins locally with the Ubuntu 26.04 toolchain.
# The build tree and unpacked development packages live in a temporary directory.
set -euo pipefail
export LC_ALL=C.UTF-8
root=$(cd -P -- "$(dirname -- "$0")" && pwd)
release=1.28.10
for tool in cc c++ curl apt-get apt-cache dpkg-deb sha256sum tar gst-inspect-1.0; do
    command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
done
work=$(mktemp -d -t linuxwinamp-build.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir debs sdk out out/lib out/plugins out/licenses

# Use the distribution's signed package indexes. Only downloads are needed.
packages=(
    meson ninja-build pkgconf-bin libpkgconf7 patchelf libgio-2.0-dev
    libgio-2.0-dev-bin libpcre2-dev libffi-dev libmount-dev libselinux-dev
    libsepol-dev libblkid-dev libsysprof-capture-4-dev zlib1g-dev libdrm-dev
    libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev liborc-0.4-dev
    libavcodec-dev libavformat-dev libavfilter-dev libavutil-dev
    libswresample-dev libswscale-dev libopenmpt-dev libmpg123-dev libogg-dev
    libvorbis-dev
)
apt-cache madison "${packages[@]}" > candidates
downloads=()
for pkg in "${packages[@]}"; do
    version=$(awk -v pkg="$pkg" '$1 == pkg && $3 !~ /esm/ && $5 !~ /esm\.ubuntu\.com/ {print $3; exit}' candidates)
    if [[ -z $version ]]; then
        echo "No public Ubuntu build package for $pkg" >&2
        exit 1
    fi
    downloads+=("$pkg=$version")
done
(cd debs && apt-get -o Acquire::Retries=2 download "${downloads[@]}")
for deb in debs/*.deb; do dpkg-deb --extract "$deb" sdk; done

for module in gst-libav gst-plugins-ugly gst-plugins-bad; do
    name="$module-$release.tar.xz"
    curl --proto '=https' --proto-redir '=https' --retry 2 -fsSL --connect-timeout 12 \
        --max-time 180 "https://gstreamer.freedesktop.org/src/$module/$name" -o "$name"
done
sha256sum --check <<'SUMS'
4805392d6f87d745642ffab4ff65cfbb8fb2b99f973400e3ecea4efb3642f3b0  gst-plugins-ugly-1.28.10.tar.xz
0a1988dff6fee52a238544187c58a843091d054b2c93bcb559cb505153930153  gst-libav-1.28.10.tar.xz
d1f977b31a955f2e4056bf76e4140aedb6514dd4ac6cf827677053b6778b37ae  gst-plugins-bad-1.28.10.tar.xz
SUMS
for archive in *.tar.xz; do tar --no-same-owner -xf "$archive"; done

# Resolve development symlinks against the runtime libraries already on the host.
sdk="$work/sdk/usr"
arch=$(cc -print-multiarch)
lib="$sdk/lib/$arch"
for link in "$lib"/*.so; do
    if [[ -L $link && ! -e $link ]]; then
        host="/usr/lib/$arch/$(readlink "$link")"
        if [[ -e $host ]]; then ln -sfn "$host" "$link"; fi
    fi
done
ln -s pkgconf "$sdk/bin/pkg-config"
export PATH="$sdk/bin:$PATH"
export PYTHONPATH="$sdk/lib/python3/dist-packages"
export LD_LIBRARY_PATH="$lib"
export PKG_CONFIG="$sdk/bin/pkgconf"
export PKG_CONFIG_LIBDIR="$lib/pkgconfig:$sdk/share/pkgconfig:$sdk/lib/pkgconfig"
export PKG_CONFIG_SYSROOT_DIR="$work/sdk"

configure() {
    local module=$1
    shift
    meson setup "build/$module" "$module-$release" --prefix="$work/install" --libdir=lib \
        --buildtype=release --wrap-mode=nofallback --auto-features=disabled "$@"
    cp "$module-$release/COPYING" "out/licenses/$module-COPYING"
}
configure gst-libav
configure gst-plugins-ugly -Dasfdemux=enabled
configure gst-plugins-bad -Dmpegdemux=enabled -Dmpegtsdemux=enabled -Dopenmpt=enabled

build_modules() {
    local module=$1 path file
    shift
    nice -n 10 ninja -j 2 -C "build/$module" "$@"
    for path in "$@"; do
        file="out/plugins/${path##*/}"
        install -m 755 "build/$module/$path" "$file"
        patchelf --set-rpath '$ORIGIN/../lib' "$file"
    done
}
build_modules gst-libav ext/libav/libgstlibav.so
build_modules gst-plugins-ugly gst/asfdemux/libgstasf.so
build_modules gst-plugins-bad gst/mpegdemux/libgstmpegpsdemux.so \
    gst/mpegtsdemux/libgstmpegtsdemux.so ext/openmpt/libgstopenmpt.so
for path in audio/libgstbadaudio-1.0.so.0 mpegts/libgstmpegts-1.0.so.0 codecparsers/libgstcodecparsers-1.0.so.0; do
    file="out/lib/${path##*/}"
    install -m 755 "build/gst-plugins-bad/gst-libs/gst/$path" "$file"
    patchelf --set-rpath '$ORIGIN' "$file"
done

# Check the actual plugins without the SDK on the loader's search path.
unset LD_LIBRARY_PATH PYTHONPATH
export GST_PLUGIN_PATH_1_0="$work/out/plugins" GST_REGISTRY_1_0="$work/registry.bin" GIO_USE_VFS=local
for factory in avdec_mpeg4 asfdemux mpegpsdemux tsdemux openmptdec; do
    gst-inspect-1.0 "$factory" > inspection
    grep -Fq "$work/out/plugins/" inspection
done

# Publish only the validated files. Existing processes retain their mapped code.
mkdir -p "$root/vendor"
bundle=$(mktemp -d "$root/vendor/linuxwinamp-gst-$release.XXXXXXXX")
cp -R out/* "$bundle/"
printf '%s\n' "$release" > "$bundle/VERSION"
ln -s "${bundle##*/}" "$bundle.link"
mv -Tf "$bundle.link" "$root/vendor/linuxwinamp-gst"
echo "LinuxWinamp GStreamer $release plugins ready in $bundle"
