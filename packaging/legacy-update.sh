#!/bin/sh
# The 0.5.2 updater reads its old filename and verifies the name inside the
# checksum too. Supply both only inside its private extracted Git archive.
set -eu
checkout=$1
case "${checkout##*/}" in
    linuxwinamp-update-*) test -f "$checkout/source.tar" || exit 0 ;;
    *) exit 0 ;;
esac
cd "$2"
legacy=linuxwinamp${3#linxamp}
ln "$3" "$legacy"
sha256sum "$legacy" >"$legacy.sha256"
