#!/bin/sh
# Install the launcher for this checkout, for the current desktop user.
set -eu
cd "$(dirname "$0")"
if [ ! -x /usr/bin/python3 ]; then
    echo "Install your distribution's Python 3.11 or newer first." >&2
    exit 1
fi
exec /usr/bin/python3 -B ./install_deps.py "$@"
