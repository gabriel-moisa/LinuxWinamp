#!/bin/sh
# For Ubuntu desktops that already have Qt, GStreamer and FFmpeg.
# Obtain missing codecs and tag support through the Ubuntu package manager.
set -eu
cd "$(dirname "$0")"
root="$(pwd -P)"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cd "$dir"
unpack() {
    version=$(apt-cache madison "$1" | awk '$3 !~ /esm/ {print $3; exit}')
    apt-get download "$1=${version:?missing Ubuntu package}"
    dpkg-deb --extract ./"${1%%/*}"_*.deb "$root/vendor"
}
if ! /usr/bin/python3 -c 'import mutagen' 2>/dev/null; then
    unpack python3-mutagen
fi
if ! gst-inspect-1.0 avdec_mpeg4 >/dev/null 2>&1; then
    unpack gstreamer1.0-libav
fi
cd "$root"
/usr/bin/python3 -c "from media import Gst; assert Gst.ElementFactory.find('avdec_mpeg4'), 'Install gstreamer1.0-libav with its dependencies'"
