#!/bin/sh
# Prepare this checkout on an Ubuntu desktop with Qt, GStreamer and FFmpeg.
set -eu
cd "$(dirname "$0")"
root="$(pwd -P)"
dir=$(mktemp -d)
trap 'rm -rf -- "$dir"' EXIT
export GST_REGISTRY_1_0="$dir/registry.bin" GIO_USE_VFS=local
export PYTHONPATH="$root/vendor/usr/lib/python3/dist-packages"
if ! /usr/bin/python3 -c 'import mutagen' 2>/dev/null; then
    version=$(apt-cache madison python3-mutagen | awk '$3 !~ /esm/ && $5 !~ /esm\.ubuntu\.com/ {print $3; exit}')
    (cd "$dir" && apt-get download "python3-mutagen=${version:?missing Ubuntu package}")
    dpkg-deb --extract "$dir"/python3-mutagen_*.deb "$root/vendor"
fi
check_plugins() {
    /usr/bin/python3 -c 'from media import Gst
required = ("avdec_mpeg4", "asfdemux", "mpegpsdemux", "tsdemux", "openmptdec")
missing = [name for name in required if not Gst.ElementFactory.find(name)]
if missing:
    raise SystemExit("Missing GStreamer plugins: " + ", ".join(missing))'
}
if ! check_plugins; then
    ./build-codecs.sh
    check_plugins
fi
