# LinxAmp for Arch Linux and CachyOS

Run the following from the project root as a regular user. The build uses the current checkout, including local edits. It works without Git and leaves the source files untouched. The last two commands use [pacman](https://man.archlinux.org/man/pacman.8.en) to inspect the package and list its files.

```sh
./packaging/arch/build.sh
cd .build/release
sha256sum -c linxamp-0.7.1-1-any.pkg.tar.zst.sha256
pacman -Qip linxamp-0.7.1-1-any.pkg.tar.zst
pacman -Qlp linxamp-0.7.1-1-any.pkg.tar.zst
```

An optional argument selects another output directory. The wrapper runs [makepkg](https://man.archlinux.org/man/makepkg.8.en) in a temporary directory, then copies the package and checksum to the destination. It leaves installation and dependency management to the user. [CachyOS also supports local builds with makepkg](https://wiki.cachyos.org/cachyos_basic/faq/).

To install the verified package locally, run the following in the same release directory. Review the pacman transaction before accepting it. The launcher test runs in a temporary profile with silent playback.

```sh
sudo pacman -U ./linxamp-0.7.1-1-any.pkg.tar.zst
/usr/bin/linxamp --status
cd ../..
./test-install.sh --system
```

When upgrading from LinuxWinamp, pacman will ask to replace the old package. Accept the replacement in the same transaction. The old command and existing file associations continue to open LinxAmp. Only LinxAmp appears in the application menu.

If a per-user shortcut still points to this checkout, `./install.sh --use-system` redirects its launchers to the installed package. For later builds, `./update.py --arch` uses your configured upstream commit and prints the install command after checking the checksum. On a branch without an upstream, use the local build script.

## Build requirements

Use [base-devel](https://archlinux.org/packages/core/any/base-devel/) and the runtime dependencies in [PKGBUILD](PKGBUILD). The build reports any missing packages. [desktop-file-utils](https://archlinux.org/packages/extra/x86_64/desktop-file-utils/files/) supplies the launcher validator.

For a local build on an up-to-date system you can install the prerequisites from your configured repositories. Keep the [CachyOS repository order](https://wiki.cachyos.org/features/optimized_repos/) as configured by the distribution.

```sh
sudo pacman -S --needed base-devel desktop-file-utils ffmpeg gst-libav \
  gst-plugins-bad gst-plugins-base gst-plugins-good gst-plugins-ugly gstreamer \
  hicolor-icon-theme python python-dbus python-gobject python-mutagen \
  python-pyqt6 qt6-base qt6-svg qt6-wayland xcb-util-cursor xcb-util-keysyms
```

- The UI uses [PyQt6](https://archlinux.org/packages/extra/x86_64/python-pyqt6/), [Qt SVG](https://archlinux.org/packages/extra/x86_64/qt6-svg/), [Qt Wayland](https://archlinux.org/packages/extra/x86_64/qt6-wayland/) and [Qt Base](https://archlinux.org/packages/extra/x86_64/qt6-base/) for X11.
- [PyGObject](https://archlinux.org/packages/extra/x86_64/python-gobject/) loads the bindings supplied by [GStreamer](https://archlinux.org/packages/extra/x86_64/gstreamer/files/). Playback uses the [base](https://archlinux.org/packages/extra/x86_64/gst-plugins-base/), [good](https://archlinux.org/packages/extra/x86_64/gst-plugins-good/), [bad](https://archlinux.org/packages/extra/x86_64/gst-plugins-bad/), [ugly](https://archlinux.org/packages/extra/x86_64/gst-plugins-ugly/) and [libav](https://archlinux.org/packages/extra/x86_64/gst-libav/) plugins.
- The player uses [Mutagen](https://archlinux.org/packages/extra/any/python-mutagen/) for tags, [FFmpeg](https://archlinux.org/packages/extra/x86_64/ffmpeg/) for conversion and [Python D-Bus](https://archlinux.org/packages/extra/x86_64/python-dbus/) for desktop integration.
- Optional packages provide [native PipeWire playback](https://archlinux.org/packages/extra/x86_64/gst-plugin-pipewire/), [tray menus](https://archlinux.org/packages/extra/x86_64/libdbusmenu-glib/files/) and [Xfce settings](https://archlinux.org/packages/extra/x86_64/xfconf/).

## What gets installed

The [shared installer](../install-tree.sh) stages the launcher, player, icons, artwork and documentation under `/usr`. It excludes build products, local data and bundled binary plugins. The package has no installation script and the launcher declares no MIME types. File associations require an explicit choice in the player.

The application has no declared distribution license. The [Arch license directory](https://wiki.archlinux.org/index.php/Licenses) at `/usr/share/licenses/linxamp/` contains a notice and the original ISC and MIT notices for the bundled assets.
