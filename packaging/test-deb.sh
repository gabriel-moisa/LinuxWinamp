#!/bin/bash
# Test an install or upgrade, launcher selection and removal in disposable mounts.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(awk '/^Version:/{print $2}' packaging/control)
deb="${1:-$PWD/.build/release/linxamp_${version}_all.deb}"
test -f "$deb" || { echo "Run ./packaging/build-deb.sh first." >&2; exit 1; }
baseline=()
if [[ -n ${2:-} ]]; then
    test "$(dpkg-deb -f "$2" Package)" = linuxwinamp
    case "$(dpkg-deb -f "$2" Version)" in
        0.2.0|0.3.1|0.4.2|0.4.3|0.4.4|0.4.5|0.5.0|0.5.1|0.5.2) ;;
        *) echo "Use a 0.2.0, 0.3.1, 0.4.2, 0.4.3, 0.4.4, 0.4.5, 0.5.0, 0.5.1 or 0.5.2 baseline package." >&2; exit 1 ;;
    esac
    baseline=(--ro-bind "$2" /previous.deb)
fi
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
# Directories in the read-only lower layer may belong to unmapped UIDs.
mkdir -p "$scratch/usr/"{bin,share/{doc/{linuxwinamp,linxamp},applications,icons/hicolor/scalable/apps,linuxwinamp/icons,linxamp/icons}}
# Copy just the installed player into the writable user's layer. dpkg needs
# to hard-link the old files for rollback when it upgrades a previous version.
for package in linuxwinamp linxamp; do
    if dpkg-query -L "$package" >"$scratch/installed" 2>/dev/null; then
        while IFS= read -r path; do
            if [[ "$path" == /usr/* && ( -f "$path" || -L "$path" ) ]]; then
                cp -P --parents -- "$path" "$scratch"
            fi
        done < "$scratch/installed"
    fi
done
mkdir "$scratch/checkout"
cp -r -- *.py packaging/check-upgrade.py install.sh test-install.sh linxamp.svg demo.mp3 icons modern_art gnome "$scratch/checkout/"
bwrap --unshare-all --uid 0 --gid 0 --die-with-parent --clearenv \
    --overlay-src /usr --overlay-src "$scratch/usr" --tmp-overlay /usr \
    --ro-bind /etc /etc --symlink usr/bin /bin --symlink usr/lib /lib \
    --symlink usr/lib64 /lib64 --symlink usr/sbin /sbin --proc /proc --dev /dev \
    --tmpfs /tmp --tmpfs /run --tmpfs /var --tmpfs /root --dir /var/log \
    --dir /var/cache --dir /var/lib/dpkg --ro-bind /var/lib/dpkg /dpkg-base \
    --bind "$scratch/checkout" /checkout --ro-bind "$deb" /linxamp.deb \
    "${baseline[@]}" \
    --setenv HOME /root --setenv USER root --setenv LANG C.UTF-8 \
    --setenv PATH /root/.local/bin:/usr/bin:/usr/sbin --setenv DEBIAN_FRONTEND noninteractive \
    --setenv GIO_USE_VFS local --setenv XDG_RUNTIME_DIR /root --setenv QT_QPA_PLATFORM offscreen --setenv LINXAMP_TEST_SINK 1 --setenv LINUXWINAMP_TEST_SINK 1 \
    --chdir /checkout -- dbus-run-session -- bash -euo pipefail <<'TEST'
tar -C /dpkg-base --exclude=./lock --exclude=./lock-frontend --exclude=./triggers/Lock -cf - . |
    tar --no-same-owner -C /var/lib/dpkg -xf -
if [[ -f /previous.deb ]]; then
    if dpkg-query -W -f='${db:Status-Status}' linxamp 2>/dev/null | grep -qx installed; then
        dpkg --no-triggers --remove linxamp
    fi
    dpkg --no-triggers --install /previous.deb
    python3 -IB /checkout/check-upgrade.py seed /tmp/upgrade-prior
fi
dpkg --no-triggers --install /linxamp.deb
test "$(dpkg-query -W -f='${db:Status-Status}' linuxwinamp 2>/dev/null || :)" != installed
test /usr/bin/linuxwinamp -ef /usr/bin/linxamp
test /usr/share/linuxwinamp/demo.mp3 -ef /usr/share/linxamp/demo.mp3
test /usr/share/linuxwinamp/gnome/metadata.json -ef /usr/share/linxamp/gnome/metadata.json
test /usr/share/linuxwinamp/gnome/extension.js -ef /usr/share/linxamp/gnome/extension.js
/usr/bin/linuxwinamp --version | grep -F 'LinxAmp '
grep -qx 'NoDisplay=true' /usr/share/applications/linuxwinamp.desktop
python3 -IB /checkout/check-upgrade.py fresh /tmp/upgrade-fresh
if [[ -f /previous.deb ]]; then
    python3 -IB /checkout/check-upgrade.py check /tmp/upgrade-prior
fi
version=$(python3 -B -c 'from launcher import VERSION; print(VERSION)')
test "$(dpkg-query -W -f='${Version}' linxamp)" = "$version"
./test-install.sh --system
mkdir -p "$HOME/.config/linxamp"
echo 'profile invariant' > "$HOME/.config/linxamp/marker"
./install.sh --no-deps
test "$HOME/.local/bin/unda" -ef /checkout/linxamp.py
linxamp --version | grep -F "$version · /checkout/linxamp.py"
linxamp &
pid=$!
bus=org.mpris.MediaPlayer2.linxamp
call() {
    gdbus call --session --timeout 5 --dest "$bus" --object-path /org/mpris/MediaPlayer2 --method "$@"
}
gdbus wait --session -t 10 "$bus"
call org.mpris.MediaPlayer2.Player.Play
./install.sh --use-system
./install.sh --use-system
test ! -e "$HOME/.local/share/applications/linxamp.desktop"
test ! -e "$HOME/.local/share/applications/linuxwinamp.desktop"
for name in linxamp linuxwinamp lw unda; do
    "$name" --version | grep -F "$version · /usr/share/linxamp/linxamp.py"
done
# The packaged command must forward to the active checkout without spawning
# a second player or resetting playback. Verify both sides of the handoff.
timeout 5 linxamp
report=$(linxamp --status)
grep -F "Invoked    LinxAmp $version · /usr/share/linxamp/linxamp.py" <<<"$report"
grep -F "Running    LinxAmp $version · /checkout/linxamp.py" <<<"$report"
grep -F "Menu uses the system package." <<<"$report"
call org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.Player PlaybackStatus | grep Playing
call org.mpris.MediaPlayer2.Quit
wait "$pid"
profile="$HOME/.config/linxamp/state.json"
cp "$profile" /tmp/saved.json
dpkg --no-triggers --remove linxamp
test ! -e /usr/bin/linxamp
test ! -L /usr/bin/linuxwinamp
test ! -e /usr/share/applications/linuxwinamp.desktop
test ! -e /usr/share/applications/linxamp.desktop
./install.sh --status | grep -F 'Broken link'
./install.sh --no-deps
for name in linxamp linuxwinamp lw unda; do
    "$name" --version | grep -F "$version · /checkout/linxamp.py"
done
grep -F '/checkout/linxamp.py' "$HOME/.local/share/applications/linxamp.desktop"
test "$(cat "$HOME/.config/linxamp/marker")" = 'profile invariant'
cmp /tmp/saved.json "$profile"
echo "Debian package and launcher recovery passed"
TEST
