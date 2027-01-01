# LinxAmp

**1.0.0 candidate on `main`** · [New controls and command reference](docs/winamp/candidate.md) · [Linux plugin API](docs/winamp/plugins.md) · [Portable packages](packaging/portable/README.md)

The [stable downloads](https://github.com/gabriel-moisa/LinxAmp/releases/latest) are still **0.7.1**. Building from `main` gives you the 1.0.0 test version. See [verification results and proposed milestones](docs/winamp/roadmap.md#100-candidate).

**Built with OpenAI Codex** · [Ghid în limba română](README.ro.md)

LinxAmp is a Linux desktop player for music, video and internet radio. Use a single window or load a classic Winamp `.wsz` skin to arrange the player, ten-band equalizer, playlist and library as separate, dockable panels.

[@gabriel-moisa](https://github.com/gabriel-moisa) built LinxAmp with OpenAI Codex. Codex helped implement the player, write and run tests, build the Debian package and prepare this documentation. Playback runs locally using PyQt6, GStreamer and FFmpeg. You can use the player without an OpenAI account or API key.

## Quick start

**[LinxAmp 0.7.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.1)** · Opt in to startup checks for stable releases and choose when to install. LinxAmp also restores missing launcher icons on KDE Plasma and Xfce. [How updates work](#update-linxamp).

**[LinxAmp 0.7.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.0)** · Dock a panel on the left or right. If the tops differ by **10% of the target height or less**, they align automatically. Hold **Ctrl** to keep your offset. See the [release checklist](docs/winamp/roadmap.md#070--playback-and-desktop-tools).

* Press **Ctrl+P** for [gapless WAV and FLAC playback, mono and output buffering](docs/winamp/sound.md#070-playback-controls), [global shortcuts and file manager actions](docs/winamp/desktop.md#070-desktop-controls) and [video preferences](docs/winamp/video.md#070-video-controls).
* Open **Library → Browse album covers** to search by artist, title or codec. **Library preferences** includes [title previews and search settings](docs/winamp/library.md#070-album-browser).
* In Modern Silver, choose **Play → [Podcasts](docs/winamp/online.md#subscribe-and-listen-in-linxamp)** or **Play → [Portable device](docs/winamp/devices.md#safe-first-sync)**. Try **Options → Layouts → [Bento](docs/winamp/modern-silver.md#bento-layout)** and [four more visualization presets](docs/winamp/visuals.md#modern-silver-in-070).

**[LinxAmp 0.6.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.6.0)** · LinuxWinamp is now LinxAmp. Use `linxamp` to launch it. [Upgrading](#update-linxamp) keeps your library, playlists, skins, window layout and file associations.

Play a track in [Modern Silver](#modern-silver), press **Ctrl+Shift+K** and click the style name beside **Random**. Try the six new [audio-reactive visualizations](docs/winamp/visuals.md#live-styles), including **Pulse Ring** and **Neon Peaks**. **F11** opens the picture at your display’s resolution, including 4K UHD, ultrawide and 8K. Use **←** and **→** to switch effects, **Esc** to return to a window and **Reattach Visualizer** to dock it. See [tray controls](#tray-clicks) for KDE Plasma, Xfce and GNOME.

Hover over a control in Modern Silver to see the current theme’s accent. Try **AUTO**, a frequency band, a menu and the playlist. The EQ lamps still show which switches are on.

New profiles open in Modern Silver with the **Good Ol' Winamp** color theme and automatic zoom. Press **Ctrl+Alt+W → LinxAmp** for the regular single-window player.

![LinxAmp 0.6.0 with the Modern Silver skin](docs/winamp/linxamp-0.6.0.png)

<details>
<summary>Earlier LinuxWinamp releases</summary>

**New in [0.5.2](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.2)** · Modern Silver became the default for new profiles. Existing profiles kept their skin, colors and zoom.

Modern Silver keeps its original EQ layout with sharper controls and live gain readings. The seek and volume sliders follow the selected color theme in both the full and compact player. You can also [save requests](#one-off-requests), send a Smart View to the player or [preview a folder of playlists](#saved-playlists).

**New in [0.5.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.1)** · Adjust one [EQ band](#equalizer-and-windows-presets) with the wheel or hold **Shift** for 0.1 dB steps. Modern Silver shows the live gain and active preset. When you [dock panels](#winamp-classic-skins-and-windows) above or below each other, they center automatically within a 10% margin.

**New in [0.5.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.0)** · Select several tracks to [edit tags and covers](#editing-tags-and-artwork), [convert files or scan ReplayGain](#audio-tools). Switch audio outputs during playback. Modern Silver has sharper buttons and an amber seek handle. There’s now a [pacman package for Arch Linux and CachyOS](#install-on-arch-linux-or-cachyos).

**New in [0.4.5](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.4.5)** · [Modern Silver](docs/winamp/modern-silver.md#other-checks) has sharper text at fractional zoom and a themed lower edge around CONFIG. On first launch, the [file association chooser](#commands-and-file-associations) suggests 11 common audio formats. Only **Set as default** changes your desktop defaults. If you saw the prompt in 0.4.4, use **Ctrl+P → File associations → Choose file types… → Common audio**.

**New in 0.4.3** · Try nine original [MilkDrop and AVS visualizations](docs/winamp/visuals.md#modern-silver-in-043) in Modern Silver. Click a Library cover to follow the selected track in a resizable Album Art window. Right-click the LCD to adjust the meters.

![LinuxWinamp 0.4.3 Modern Silver with Northern Lights, the equalizer and a sample library](docs/winamp/linuxwinamp-0.4.3.png)

**New in 0.4.2** · Press **Ctrl+Alt+W → Modern Silver** for a built-in player with a playlist editor and a media library with a navigation tree. [Three layouts](#modern-silver) arrange these windows for music, EQ adjustments or video and visualizations.

**New in 0.4.1** · [Preview Classic skins](#winamp-classic-skins-and-windows), manage copies and use **Alt+W** to hide just the player. Long titles, shaped controls and the Library and Thinger frames now follow the selected skin more closely. Apple Lossless tracks with a missing bitrate can display their average audio bitrate.

**New in 0.4.0** · [Request tracks](#playlist-editing-and-requests) without rearranging the list. Edit the title or path of one copy, review duplicates and missing files, reread tags, and sort by title, filename or folder in either layout.

**New in 0.3.2** · [Classic skins](#winamp-classic-skins-and-windows) can appear in your preferred order. The silver title buttons sit inside the rounded corners, and the Dock button leaves room for compact playlist titles. Older skins can use alternate clock digits, shorter sliders and more playlist color formats. If a radio station changes its name, reimporting its playlist updates the title in managed copies under `~/Music`.

**New in 0.3.1** · Choose from [50 equalizer presets](#equalizer-and-windows-presets) in the regular player or Classic. Classic panels show a small arrow while docking and the EQ returns immediately on XWayland. [Music and playlist files](#music-folder) default to `~/Music`.

**New in 0.3.0** · Rate songs, browse your library by genre, artist and album, and save [Smart Views](#smart-views). [Watched folders](#watched-folders) can scan at startup or on a schedule. Hold **Shift+↑** or **Shift+↓** to select tracks. Each [Classic panel](#winamp-classic-skins-and-windows) can keep its own zoom.

</details>

To try a separate profile alongside your regular player, use `linxamp --preview` after installation or `./linxamp.py --preview` from this checkout. See the [window and tray guide](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/window-preview.md). Use **Ctrl+Q** to close the old player before upgrading. Keep a [profile backup](#settings-and-backups) if you might return to an older version. Older versions can discard new settings.

Choose one installation method. For a system-wide Ubuntu installation, [install the Debian package](#install-the-debian-package). On Arch Linux or CachyOS, [install the pacman package](#install-on-arch-linux-or-cachyos). For a per-user launcher, [install from a checkout](#install-from-a-checkout-on-linux) and keep the source folder in place.

On first launch, press **Play** to hear the included 36-second demo. Drag in a music folder or press **Ctrl+L** to open a radio stream. Press **Ctrl+P** to choose one of 12 interface languages. The default is English.

| I want to… | Guide |
| --- | --- |
| Arrange the player and equalizer | [Modern Silver](#modern-silver) · [Classic skins and docking](#winamp-classic-skins-and-windows) · [Colors](#colors) · [Transparency](#transparency) |
| Organize my music | [Library](#playback-and-library) · [Watched folders](#watched-folders) · [Smart Views](#smart-views) · [Columns](#columns) · [Saved playlists](#saved-playlists) |
| Listen to a station or adjust the sound | [Internet radio](#internet-radio) · [Equalizer](#equalizer-and-windows-presets) · [ReplayGain](#replaygain) |
| Set up a desktop or migrate a library | [Xubuntu and other desktops](#xubuntu-and-other-desktops) · [Moving music from Windows](#moving-music-from-windows) · [Backups](#settings-and-backups) |
| Keep the player up to date | [Update instructions](#update-linxamp) · [Check the running version](#which-copy-is-running) |
| Find a command or test the player | [Keyboard shortcuts](#familiar-controls) · [Verification](#verify) · [Scope and credits](#scope-and-credits) |
| Compare features with Windows Winamp | [Next releases](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/roadmap.md) · [Feature inventory and implementation plan](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/README.md) · [Shortcut comparison](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/shortcuts.md) |

## Install the Debian package

Save the [LinxAmp 0.7.1 package](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp_0.7.1_all.deb) and its [SHA-256 checksum](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp_0.7.1_all.deb.sha256) in the same folder. On Ubuntu or Xubuntu 24.04 or 26.04, run the following commands in that folder.

```sh
sha256sum -c linxamp_0.7.1_all.deb.sha256 &&
    sudo apt install ./linxamp_0.7.1_all.deb
```

To build from the latest source, run these commands first, then verify and install the package as above.

```sh
sudo apt install git python3 dpkg desktop-file-utils
git clone https://github.com/gabriel-moisa/LinxAmp.git
cd LinxAmp
./packaging/build-deb.sh
cd .build/release
```

Open LinxAmp from the application menu or run `/usr/bin/linxamp`. APT installs distribution versions of Qt, GStreamer and FFmpeg. The package includes the application, the lightning bolt icon, the desktop launcher and the demo. Choose [file associations](#commands-and-file-associations) on first launch. Personal playlists, saved skins and local plugin builds are excluded. Your settings and library remain in your home directory after `sudo apt remove linxamp`.

If you also ran `./install.sh` from a checkout, the per-user menu entry and `~/.local/bin/linxamp` can still point to that checkout. Quit the running player first and use `/usr/bin/linxamp` to test the packaged copy. Both installations share one profile and one running instance.

From the project root, run `./test-install.sh --system` after installing the package to verify the launcher, playlist import and playback in a temporary profile with a silent output.

## Install on Arch Linux or CachyOS

Save the [pacman package](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp-0.7.1-1-any.pkg.tar.zst) and [SHA-256 checksum](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp-0.7.1-1-any.pkg.tar.zst.sha256) in the same folder. Run these commands there and review the proposed installation before confirming.

```sh
sha256sum -c linxamp-0.7.1-1-any.pkg.tar.zst.sha256 &&
    sudo pacman -U ./linxamp-0.7.1-1-any.pkg.tar.zst
```

For a local build and a list of dependencies, see the [Arch Linux and CachyOS guide](packaging/arch/README.md).

## Install from a checkout on Linux

Run these commands as your desktop user with Git installed. Skip the first two lines if you are already in the project directory. The system interpreter must be Python 3.11 or newer and the runtime needs Qt 6.4 or newer with PyQt6.

```sh
git clone https://github.com/gabriel-moisa/LinxAmp.git
cd LinxAmp
./install.sh --dry-run
./install.sh
./install.sh --check
```

The installer reads the distribution ID and desktop session, loads the available Qt platform plugins and probes the Python modules, GStreamer elements, audio backends, subtitle renderer, FFmpeg and launcher tools. It proposes packages only for missing capabilities. The normal install uses the distribution package manager in a terminal and requests sudo only for its package command. Review the proposed changes at the package manager prompt. The launcher and user settings stay in your home directory. No desktop, compositor or audio server is switched by the installer.

* **--dry-run** prints the proposed command without installing packages or creating shortcuts.
* **--check** performs the probes and returns a nonzero exit status for missing capabilities, including optional codecs.
* **--no-deps** registers the launcher when the core dependencies are available. It skips package installation and warns about missing extras. Use this for preconfigured systems or managed deployments.

On openSUSE Tumbleweed, the installer uses Zypper. On Arch Linux and CachyOS you can also [build a local pacman package](packaging/arch/README.md).

| Package tool | Distributions recognized by the checkout installer |
| --- | --- |
| Pacman | CachyOS, Arch Linux, EndeavourOS, Garuda, Manjaro |
| Zypper | openSUSE Tumbleweed |
| APT | Ubuntu, Xubuntu, Debian, Linux Mint, Pop!_OS, KDE neon, Zorin OS |
| DNF | Fedora |

Availability varies by release and enabled repositories, especially for codecs. The installer uses your configured repositories. It leaves system upgrades and repository configuration to you. On other distributions and immutable editions, use `./install.sh --check-core` to check a prepared runtime. Use `--no-deps` to register the launcher. If you change desktops, rerun the checks for additional Qt platform plugins.

### Xubuntu and other desktops

On Xfce the player reads the GTK theme name from Xfconf, watches for changes, and uses the panel's Status Tray if present. With Xfwm compositing disabled on X11, the player temporarily draws opaque panels and retains the saved transparency. On GNOME the player reads the desktop color preference. Other desktops use Qt's color preference or the application palette. Manual Light, Dark and custom colors remain available.

The session is checked at every launch. An explicit `QT_QPA_PLATFORM` takes precedence. X11 uses XCB. A Wayland session with a local X display can use both backends. Classic skins prefer XWayland for edge snapping and the regular interface prefers native Wayland. With only a Wayland display, placement belongs to the compositor.

Verification includes isolated Xfce sessions with Xfwm, Xfconf and the panel using Ubuntu 24.04 and 26.04 packages on x86-64, plus the Ubuntu 26.04 GNOME desktop. These checks do not cover every Xubuntu image, graphics driver, architecture or distribution.

On Ubuntu 24.04, a GLib error when quitting the panel can come from the panel itself. With LinxAmp closed, the error appeared in all three trials with `xfce4-panel 4.18.4-1build2` and in none of three with `4.18.4-1ubuntu0.1` on the same system. Check `apt policy xfce4-panel` and apply the [Ubuntu panel update](https://www.ubuntuupdates.org/package/core/noble/universe/updates/xfce4-panel) if needed.

### Optional private codecs on Ubuntu 26.04

For a checkout with the desktop dependencies and toolchain already present, run `./prepare-local.sh` to prepare local codecs, then run `./linxamp.py`. Skip this step when the distribution provides the plugins. A local binary bundle built for a newer GStreamer minor release is ignored on an older runtime.

The preparation script checks for Mutagen and the required codecs. Missing dependencies go under `vendor/`. On Ubuntu 26.04, `build-codecs.sh` uses curl, the public Ubuntu package indexes and a temporary build directory. It verifies checksums for three [GStreamer 1.28.10 source archives](https://gstreamer.freedesktop.org/releases/1.28/), builds the libav, ASF, MPEG and OpenMPT plugins and checks that they load against existing runtime libraries. It runs without sudo. Development packages are unpacked only in the temporary directory. The private bundle includes the upstream licenses and is specific to the local architecture and runtime ABI. Run `./build-codecs.sh` again after changing the shared libraries. Close the player before removing an old bundle. Bundled plugins need separate updates when new upstream versions are released.

For a distribution-managed installation, the corresponding Ubuntu package names are below. The private build is optional if all the plugins are already available.

On Ubuntu 26.04, include `qt6-svg-plugins` for the application icon, tray icon and controls. Ubuntu 24.04 includes those plugins in `libqt6svg6`. The Debian package and checkout installer select the appropriate dependency.

```text
python3-pyqt6 python3-pyqt6.qtsvg qt6-wayland python3-gi python3-dbus
python3-mutagen gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base
gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly
gstreamer1.0-libav gstreamer1.0-pipewire gstreamer1.0-x gstreamer1.0-tools ffmpeg
desktop-file-utils dbus-daemon libglib2.0-bin
```

## Update LinxAmp

**Startup checks are optional.** Choose **Enable checks** or **No thanks** at the first prompt. Change this later in **Ctrl+P → Check for updates at startup**. When enabled, LinxAmp checks GitHub for the latest stable release in the background on each launch. Playback continues normally when offline.

For official Git checkouts on `main` tracking `origin/main`, choose **Install** to update to the displayed release or **Later** to defer until the next launch. LinxAmp checks dependencies and keeps playing. Quit with **Ctrl+Q** and reopen when you want to use the new version. For system packages, choose **Open release page** to see the downloads and confirm installation in your package manager.

Run `linxamp --status` to check which copy you use. On a version before 0.6.0, use `linuxwinamp --status`. Close the old player with **Ctrl+Q** before switching to LinxAmp.

* **System package** · Follow the [Debian](#install-the-debian-package) or [Arch and CachyOS](#install-on-arch-linux-or-cachyos) instructions. The `linxamp` package replaces `linuxwinamp`. Your package manager may ask you to confirm removal of the old package.
* **Git checkout** · Keep the existing folder. Use `git remote -v` to check the upstream. If `origin` still points to the former public HTTPS URL, run `git remote set-url origin https://github.com/gabriel-moisa/LinxAmp.git`. Keep your own fork or SSH setup if you use one.
* **Building a package from a 0.5.2 checkout** · The 0.5.2 updater writes a package and checksum with the old `linuxwinamp` filename prefix. The package itself installs LinxAmp. To get the new filenames immediately, run `./update.py` first, then `./update.py --deb` or `./update.py --arch`.

Run the following manual commands as your normal user from the project directory. They follow the upstream configured for the current branch.

| Command | What it does |
| --- | --- |
| `./update.py --check` | Fetch the upstream branch and compare committed versions. Leave the working files and running player alone. |
| `./update.py` | Check required runtime dependencies in a temporary copy, then advance the checkout by fast-forward. |
| `./update.py --deb` | Build and verify a Debian package from the upstream commit, fast-forward the checkout and print the APT install command. |
| `./update.py --arch` | Build and verify a local Arch or CachyOS package with makepkg and print the pacman install command. Requires a branch with a configured upstream that contains the Arch recipe. |

**Updating a per-user checkout from its tracked branch** · Refresh the command links and the `linxamp.desktop` menu entry. Run these commands from the checkout used by your menu.

```sh
./update.py && ./install.sh --no-deps
```

Open LinxAmp and use `linxamp --status` to check the running version. Your explicit desktop choices remain in place. If you have never set a default for a format, the desktop may choose a different fallback. Use [File associations](#commands-and-file-associations) to change individual formats.

For either package format the updater stages both files on the destination drive and checks the package name and SHA-256 digest before advancing the checkout. If the disk is full, an output is blocked or the checksum is wrong, correct the problem and repeat the same command.

To upgrade the system copy, run the APT or pacman command printed by the updater. It can rebuild the package even when the checkout is current. The package and checksum go into `.build/release/`.

The updater leaves the chosen launcher and running player alone. Choose **Quit** when you are ready, then reopen the player and press **F1** to verify the version. An older checkout without the updater can get it with `git pull --ff-only --no-overwrite-ignore` from a clean working tree.

Local edits to tracked files, divergent commits or a conflict with a local file stop the update. Keep personal playlists outside the checkout or in the ignored playlist files. If the required runtime check fails, review the missing packages before retrying. `./install.sh --check-core` runs the same check for your current checkout. Optional codecs can be checked separately with `./install.sh --check`.

## Desktop launcher

### Which copy is running?

From version 0.1.2, press **F1** for the running version, Qt version and display backend. Hover over the version to see the script path. In a terminal, `linxamp --version` identifies the copy the shell would start. Both `--version` and `--help` work without a display and leave the running player alone.

`linxamp --status` shows the invoked copy, the running player, the terminal path, the desktop entry and the installed package version. It checks available Debian, pacman and RPM databases. It queries the existing session over D-Bus without activating the window. An older player can report its presence without a version. If you have an older command on your PATH, use `./install.sh --status` from an updated checkout.

After switching launchers, **Invoked** may show the package while **Running** still shows the checkout. Choose **Quit** when you are ready to stop playback, then reopen the player. Both copies share one profile.

If the menu still opens your checkout after an APT update, run the following from the checkout as your normal user.

| Command | Effect |
| --- | --- |
| `./install.sh --status` | Show the checkout, terminal target, menu entry and system package version without changing them. |
| `./install.sh --use-system` | Use the installed package in the menu and redirect this checkout’s existing command links to `/usr/bin/linxamp`. |
| `./install.sh --no-deps` | Register this checkout again without installing packages. |

Both installation directions preserve custom desktop entries. If you move the checkout, rerun the installer from its new directory. It recognizes the previous launcher when the old path is gone and the old command link and generated menu entry agree.

If removing the Debian package leaves a broken command link, run `./install.sh --status` from the checkout to identify it. Use `./install.sh --no-deps` to restore the checkout if the runtime is still installed. Otherwise use `./install.sh` to check and install missing dependencies.

### Commands and file associations

The [lightning bolt](linxamp.svg) identifies LinxAmp in the dock, task switcher and notification area. Run `linxamp` with file paths, folders or HTTP(S) URLs. The `linuxwinamp` command still works, and a hidden `linuxwinamp.desktop` entry keeps existing file associations working. The per-user installer also provides `lw` and `unda` if those names are free. Run `./install.sh` to add the checkout to your application menu. Repeat installation if you move it.

The installed player offers **File associations** once per profile and shows the current app for each format. The first 11 audio rows, from MP3 through APE, start checked. Playlists and video stay unchecked. If you saw the prompt in 0.4.4, it won’t appear again after upgrading.

* Click a checkbox, format name or group name to toggle it. The arrow expands or collapses a group.
* Click **Set as default** to apply the checked formats to your account. To keep your defaults, click **Skip**, press **Esc** or close the window. Preview profiles and command-line imports never set associations.
* Open **Settings (Ctrl+P) → File associations → Choose file types…** to start with empty boxes. Click **Common audio** to replace the current selection with the 11 suggestions. Clearing a box never removes an existing default.

Linux file managers use content types, so some extensions share one choice, such as M3U and M3U8. Double-clicking an associated file plays it unless you enabled **Enqueue on double-click**. To switch back, choose another default in your file manager. LinxAmp respects that choice on future launches.

LinuxWinamp 0.3.0 added SND, VOC, Wave64 (`.w64`), ASF and MPEG-2 elementary video (`.m2v`) to the file picker and folder scans. Some file managers label Wave64 as generic data. Use **Add → Files** in that case. Raw M2V can play without a reported duration or a working seek bar. Playback depends on the codecs inside the file and your installed plugins.

If Left or Right near the start of a local FLAC gives **Internal data stream error** on GStreamer 1.28, upgrade to 0.3.0 or later. LinxAmp indexes the first audio frame in memory. It leaves the file and its tags untouched. After updating, press **Ctrl+Q** and restart the player to load the fix.

## Settings and backups

On the first launch after upgrading, LinxAmp moves your profile from `~/.config/linuxwinamp/` to `~/.config/linxamp/` and your data from `~/.local/share/linuxwinamp/` to `~/.local/share/linxamp/`. Symbolic links keep the old paths working. If a destination folder already exists, LinxAmp uses it and leaves the old folder separate. If the filesystem prevents the move, the player can still read the old folder.

To make a backup, close LinxAmp and copy both the configuration and data folders, including `skins/`. Check any separate older copies too. If you set `XDG_CONFIG_HOME` or `XDG_DATA_HOME`, look for the `linxamp` folders there. Back up your music separately.

Settings and collections live in `$XDG_CONFIG_HOME/linxamp/state.json` or `~/.config/linxamp/state.json`. Tracks are referenced by location. Removing entries from a list leaves the files intact. Saving edited tags changes the selected file. Conversion uses FFmpeg and refuses existing output paths.

Auto-save runs in the background. During a long import, LinxAmp saves progress at least every ten seconds while the interface is responsive. Closing the player flushes the latest changes. Each successful save replaces the settings file atomically and keeps a previous snapshot in `state.json.bak`. If settings are unreadable, LinxAmp tries the backup and keeps the damaged file under `state-damaged-*.json` on the next save. These files can include local paths and private stream URLs.

For collections with 4,096 or more named streams, LinxAmp stores station names and large lists in private `catalog-*.json` files next to the settings. This lets volume, theme and history updates reuse the saved list. When two snapshots share the same catalog, LinxAmp keeps a separate `.json.bak` copy and verifies the catalog checksum when loading. Back up the entire LinxAmp configuration folder to keep both current and previous catalogs. To move a playlist to a different player or an older LinxAmp release, export it as M3U8.

### Large libraries

LinxAmp displays saved paths immediately and loads tags for the remaining tracks in the background. The scanner stores local file paths, sizes, modification times and tags in `metadata.sqlite3` next to `state.json`. It rechecks files when reopening the player or importing them again. Stream URLs are excluded from this index. Removing entries from the library may leave cached tags. To clear the index, close LinxAmp and remove `metadata.sqlite3`. LinxAmp rebuilds it from the saved collections.

## Music folder

Open music, add folders, import or save playlists, convert audio and import or export EQ presets starting in `~/Music`. You can still choose another location. Editing a watched folder starts at its current path. A bare filename on the command line is looked up in the current directory first, then in `~/Music`. Explicit paths and paths relative to a playlist keep their usual meaning.

Choose **Add → Add to library → ~/Music** for a one-time scan. This keeps the queue and skips playlist files. Use **Watched folders** if you want automatic scans. LinxAmp creates the folder when needed. If the path is blocked, the file pickers open in your home directory and the shortcut reports the problem.

## Playback and library

* Use **Add → Files** or drag files into the window to append tracks. **Open files** replaces the queue and starts playback. **Open playlist** accepts M3U, M3U8, PLS, XSPF and common XML-based WPL, ASX and B4S files. Export to M3U, M3U8, PLS or XSPF.
* Choose **Add → Add to library → Files** or **Folder** to index music without changing what is playing. Reimporting a path refreshes its tags and keeps one library entry. The current queue, selection, named playlists and playback position stay in place.
* In **Library**, narrow the list by **Audio**, **Video** or **Streams**, then genre, artist and album. **Unknown** selects a missing tag. The next choices follow your selection from left to right. Search narrows the results further. **Reset** clears the dropdowns and keeps the search text. The same filters work in a detached Classic library.
* Selecting **Audio** or **Video** starts a background check of local containers such as MP4. LinxAmp uses FFprobe to distinguish a movie from an audio track with cover art, then caches the result by path, size and modification time. Reimport a changed file to refresh it. An unreadable or unidentified container stays in **All media**. **Streams** lists HTTP and HTTPS sources without connecting to them.
* Opening a file through Ubuntu reuses the running instance through the session bus. Enable **Enqueue on double-click** to append external files and library selections.
* Use **Add → Import playlists** or `linxamp --import-playlist RADIO.m3u8` to save named playlists while keeping your queue, library and playback intact. You can select multiple files. The running player reads imports in the background. Playback controls remain available while the command waits for the player to merge the lists. If the player closes before it saves the import, LinxAmp keeps a private copy for the next launch. An identical list with the same name is reused. Different lists with the same name get a numbered suffix.
* Search ignores case and common accents. Saved playlists with station names starting with country tags show a country selector with station counts. Switching countries or choosing **All countries** keeps your search phrase. You can also type `[RO] bucuresti` or `[US] smooth jazz`. In a filtered named playlist, **Play** and **Add to queue** use the visible results. Clearing the search restores the full list.
* Linux desktop controls can show the current cover through MPRIS. When artwork is available, LinxAmp writes a PNG preview up to 512 pixels wide or tall in a private temporary directory. It removes its preview when you change tracks or quit normally. Desktop clients may keep their own copies.
* Right-click tracks to reorder, play next, edit tags or convert audio. Drag selected rows to rearrange the queue. Click a column heading to sort. The library collects opened tracks. Favorites and the 500 most recent distinct plays survive restart. Tracks enter History after playback begins.
* **Convert** extracts the first audio track to FLAC, MP3, WAV, Opus or AAC. You can keep listening and cancel with Esc while FFmpeg runs. LinxAmp stages the result beside the destination, preserves existing files and adds successful conversions to the queue. Quitting waits for an active conversion to finish.
* Shuffle plays each queue entry once per pass, including duplicate entries. **Play next** moves selected tracks behind the current entry and gives them priority in shuffle. Repeat track keeps playing the current track until you advance or change the repeat mode. Previous retraces the shuffle order, including across queue edits.
* Use the ten-band equalizer, preamp, balance, built-in presets and custom presets. The application volume, mute and fades apply after the equalizer and peak limiter.
* Set **Crossfade** in Settings for sequential local audio. Pausing freezes both tracks and their relative levels. Seeking during an overlap keeps the new track. Seeking near the end of a song shortens the overlap to the time remaining. Shuffle and single-track repeat disable automatic crossfading. If the next track has an unknown duration or is shorter than or equal to the selected overlap, it waits until the current track ends.
* If a local file is missing or cannot be decoded when the queue advances automatically, LinxAmp shows the filename and tries the next entry. The original queue stays intact. A full queue of consecutive failures stops playback even with playlist repeat enabled. Opening a failed track manually still shows the error.
* Click the visualization to switch between spectrum and waveform.
* If the desktop provides a tray, closing the window hides it by default. Choose **Quit** or press Ctrl+Q to exit. If no tray exists, the close control exits. Global media keys depend on the desktop's MPRIS support.
* On GNOME with an active indicator host and `gir1.2-dbusmenu-glib-0.4`, LinxAmp exports its menu directly. Playback and visibility commands avoid creating persistent launch notifications. If the panel goes away while LinxAmp is hidden, the window reappears. Other desktops and installations without the optional binding use the Qt tray.

### Audio tools

Select tracks in the playlist or library and right-click. The Modern Silver **File** menu also offers these tools.

* **Convert selection…** saves copies in `~/Music` by default. Choose a format and use the field buttons to build a name such as `{album}/{track} - {title}`. Save the settings as a preset, then **Preview** the paths. Existing files are skipped. **Add to queue** appends only completed copies. [Conversion and metadata details](docs/winamp/tags.md#convert-a-selection)
* **Scan ReplayGain** measures individual tracks or groups the selection by album. Select a whole album for an album measurement. Review the results, then choose **Save checked files** to update tags. WAV supports preview only. Opus stores R128 gains. [Scan and review](docs/winamp/sound.md#050)

Use **Audio output** in the playback menu to switch devices immediately, or **Ctrl+P** to choose and save a device. LinxAmp remembers the choice on PulseAudio and PipeWire-Pulse and returns to the system default if the device disconnects. The desktop default stays unchanged.

### Editing tags and artwork

Press **Alt+3** for one local file, or select several tracks and choose **Edit selected files**. Tick only the fields you want to change. Leaving a checked field empty removes that tag. Choose a JPEG or PNG to replace the embedded front cover. **Review changes** shows the proposed edits for each file before **Save**. You can [retry just the failed files](docs/winamp/tags.md#050).

### Tray clicks

On KDE Plasma or Xfce with Status Tray, left-click the lightning bolt to hide or restore LinxAmp. Right-click for the menu. Middle-click toggles playback. Hiding keeps the audio playing and restores detached panels, the current **J** search, pending settings edits and any open video window when you return.

KDE Plasma uses its built-in system tray. We verified left-click on Plasma 6.6.7 with X11 and with KWin on Wayland. On native Wayland, KWin can reposition detached windows when they return, so two panels may overlap.

The player gives a restarting panel about two seconds to recover. If the tray stays unavailable, the hidden player reappears. This also covers legacy XEmbed trays on X11. The Classic search keeps the cursor and any selected text across a tray restore.

On Ubuntu, [GNOME AppIndicators](https://github.com/ubuntu/gnome-shell-extension-appindicator/blob/master/indicatorStatusIcon.js) usually handles a single left click as a menu request. The optional **LinxAmp Tray Click** extension changes that button only on the LinxAmp indicator. It requires the AppIndicator host and `gir1.2-dbusmenu-glib-0.4`. Tested with GNOME Shell 46 and 50.

1. In **Settings**, select **Single click on tray icon (GNOME extension)** and press **Save**. You can also run `linxamp --enable-tray-click` as your desktop user.
2. Sign out of GNOME and back in when convenient.
3. Run `linxamp --status` and look for **Tray click  active**.

GNOME loads the extension through a per-user link to the installation's `gnome` directory. Extension updates take effect at the next login. To restore the original click behavior, or before moving or uninstalling that copy, clear the checkbox and save, or run `linxamp --disable-tray-click` from the same installation.

### Columns

When a column checkbox has focus, press **Space** to toggle it, **Enter** to save the selection or **Esc** to leave the existing columns unchanged. Keep at least one field besides the row number.

Click the **Columns** button beside Search or right-click a column heading. Choose the fields to show and click **Save**. The choice applies to the queue, library, playlists, favorites and history. **Reset** restores the five original fields and turns **Hide empty columns** back on.

By default, a column appears when at least one visible entry has a value. LinxAmp checks again after filtering or reading more tags. If all chosen details are empty, the title stays visible so you can identify the tracks. Saved radio labels can supply a two-letter country code, format and bitrate without opening a connection. These values describe the saved station listing. Changing columns leaves the original files and playlist titles intact.

Choose **Rating** in the column selector to show stars in any collection. Select one or more tracks and open **Rating** from the right-click menu or **Shift+F10**. In the submenu, press **1–5** to set a rating, or **0** for **Unrated**. The Classic playlist editor offers the same menu. Click the column heading to sort. With **Hide empty columns** enabled, the column appears once a visible track has a rating.

Ratings are stored by path or station URL in the private player profile. Duplicate entries share a rating across all views. Removing a track from a list keeps its rating. Choose **Unrated** to remove the rating itself. Favorites and file tags are independent. **Locate file** transfers a rating and asks which to keep if two ratings disagree.

The column selector also offers **Play count**, **Last played**, **Date added** and **Last updated**. Dates display in local time. Reimporting a local file or saving its tags updates the library date without replacing its original addition date. Removing it from the library clears its library dates. An em dash marks missing information. The player leaves dates and counts from older profiles unknown.

### Listening history

LinxAmp keeps the 500 most recent distinct items in **History**. A track enters History when playback begins. A play counts after 30 seconds or 50% of a known duration, whichever comes first. Change both thresholds in **Settings**. Set the percentage to **Off** to use elapsed playback alone. For live streams with no duration only the time threshold applies. Pause, stalls and jumping forward add no listening time. A reconnect continues one play. Repeating a track starts another. Each side of a crossfade can qualify once.

**Remember local plays** and **Remember stream plays** control new history and play counts independently. Both start enabled. Turn both off to stop tracking. These options leave existing records in place. A stream record can contain its full URL. Clear the recent list separately from **History → ⋯ → Reset play statistics**, which clears all counts and last-played times across views, including filtered-out items. Ratings, library dates and Favorites remain. Older backups may contain earlier records.

### Watched folders

1. Choose **Add → Watched folders** or **Library → … → Watched folders**. Click **Add** and choose a local music folder. Select **Rescan now** to establish a baseline. You can close the dialog during a scan or cancel it. A completed scan adds new media and refreshes changed tags without replacing the queue.
2. Optionally select **Rescan on startup** or choose an interval from 1 to 1,440 minutes while the player is running. Both options start off. The player runs one folder scan at a time and waits for pending imports. It skips symbolic links, playlists and other mounted filesystems inside a folder. Add a mounted volume separately. Nested watches avoid duplicate paths.
3. If an observed file disappears, reopen **Watched folders** and review the paths. Select individual entries or use **Select all**, then **Remove from library**. Confirm to run a fresh scan. If a selected file returns before confirmation completes, review the new list. The action affects library membership and import dates only. Files, favorites, ratings, play counts, saved playlists and the queue stay intact.

**Change folder** replaces a watch. **Stop watching** leaves existing library entries in place. A disconnected drive, changed folder identity, inaccessible subfolder or interrupted scan keeps the previous library. Reconnect and rescan. If the device or folder was replaced intentionally, select it again using **Change folder** to establish a fresh baseline.

Watched paths and scan preferences live in the player profile. The private `watch-index.jsonl` cache records observed paths, identities, sizes and file timestamps. A missing or unreadable cache starts a fresh baseline. Only paths observed by a completed scan can appear in the removal list. Stopping the last watch clears the cache.

### Smart Views

Open **Library** and choose a **Smart View** at the bottom of the window. Try **Unrated**, **Most played**, **Recently added**, **Never played**, **Recently played** or **Liked but overlooked**. The first entry in the dropdown returns to the full library. **Reset** clears the Smart View and the media, genre, artist and album filters. Clear the search field separately.

Use the filter button beside the dropdown or **Library → … → Smart Views**. Choose **New Smart View** or **Save a copy** of a preset. Give it a name and a media type. A view scoped to Audio, Video or Streams fixes the type while active. Set the sort order in the editor. Clicking a column heading temporarily overrides it without rearranging the library. You can rename, edit, reorder and delete your own views. The rules and their order survive restarts. Each session starts with the views deselected.

* **Match all** requires every condition. **Match any** requires one or more. Apply either to the rules inside a group and again to the groups themselves. **Not** reverses one rule or a whole group. Each view supports up to 12 groups with 12 rules each.
* **Text** ignores case and Latin accents. Quotes and punctuation match literally. Choose **Is empty** for missing tags. **Year** reads the year from the Date tag. **Date** itself is searchable as text.
* **Time** accepts seconds, `4:30` or `1:04:30`, at the whole-second precision of the display. **Rating** uses 0–5, including 0 for unrated. A play count of 0 includes tracks with no listening record. Unknown durations and missing track numbers match **Is empty**.
* **Last played**, **Date added** and **Last updated** accept local calendar dates such as `2026-03-15` or a number of days. Rolling rules use 24-hour days and refresh about once a minute while the library is open. The exact boundary counts as **In the last**. Use **Is empty** to include tracks with no known date.

**Liked but overlooked** finds local audio with at least four stars and either no plays or a last play more than 30 days ago. Never-played songs come first. Use **Play results** to start a separate queue in that order. Use **… → Save results as playlist** for a named copy. A qualifying play removes a song from the live view. The current queue and the saved copy keep the song.

### Colors

Open **Colors** from the main menu or right-click a classic panel. Choose Midnight, Forest, Copper, Plum or Glacier. **Custom…** opens a live preview. Click a swatch or type a `#RRGGBB` value for Frame, Background, Text and Accent. Enter a name and choose **Save**. Reuse the selected custom name to edit it or enter a new name to save a copy. Cancel restores the previous colors.

The selected palette follows the player across skins and restarts. **Original colors** restores each skin’s own colors. **Delete preset** removes a saved custom palette. Skin archives and album covers stay untouched.

### Transparency

Choose **Transparency** in the main menu or right-click a classic panel. Presets cover 0% (opaque) to 70% transparency. The slider under **Settings** previews each percentage on the player and detached modules. Cancel restores the previous value. The default is 20%. The regular interface keeps its foreground text opaque.

### Windows

Choose **Ctrl+Alt+W → LinxAmp** for the regular interface. The active palette follows you when you switch skins. Choose **Colors → Original colors** to use the regular player’s light or dark theme, which follows your desktop by default.

The top-right buttons minimize, maximize or restore, and close the player. Double-click empty space on the title bar to maximize or restore. Right-click it or use the LinxAmp icon for the window menu. **Alt+Space** can also open a desktop-provided window menu. Drag the title bar to move the window and use any edge or corner to resize it. The desktop controls snapping and tiling.

LinxAmp remembers the normal window size and maximized state on exit. The equalizer opens in a separate window so you can browse and control playback during adjustments. Opening it again brings that window forward. Hiding the player in the tray also hides its equalizer.

### Modern Silver

**0.5.0** · The full player and compact bar share the same playback symbols. Buttons keep a clear margin around each icon when you hover or press. The clock, menus, playlist and EQ labels follow both skin zoom and desktop scaling. Try [the visual checks](docs/winamp/modern-silver.md#other-checks) at 130% with **Good Ol' Winamp**.

To try the default look in an existing profile, choose **Ctrl+Alt+W → Modern Silver**. In the **CONFIG** drawer, open **Color Themes** and double-click **Good Ol' Winamp**. Choose **Options → Scale → Automatic** to let the player fit your screen. Switching skins keeps the current track and queue.

At **100%** the player starts at **354 × 164**. Drag its right edge to widen the display at the same zoom.

For the familiar two-column layout, choose **Options → Layouts → Modern Silver → Media Library**. The playlist sits beside the player and the Library spans both windows. **Equalizer** opens the lower drawer with the playlist on the right. **Visualizations** widens the player, centers the EQ, hides the playlist and opens the Library below. Save a custom arrangement with **Layouts → Save layout** before applying a preset.

* **CONFIG** or the arrow below it opens and closes the lower drawer. The lower arrow closes it too. **Alt+G** takes you to the **Equalizer** tab or hides it when already selected. Hiding the drawer leaves the audio settings active.
* The small **EQ** indicator on the main display and **ON** switch EQ processing on and off. **PRESETS → Browse presets…** opens the list. Double-click a name or press **Load** to apply it. All 50 built-in presets set **Preamp** to **0.0 dB**. Saved and imported curves keep their own preamp.
* **Options** in the drawer controls docking, menu behavior, WindowShade and playback settings. In **Color Themes**, select a theme and press **Switch** or double-click it. **Default** restores Modern Silver’s original blue displays. The drawer includes 66 Winamp Modern variants along with LinxAmp and custom palettes.
* Click the analyzer on the right of the main display to cycle through **Spectrum Analyzer → Oscilloscope → VU Meter → Disabled**. Right-click it to adjust bar and peak speeds, VU smoothing or the oscilloscope style. The same menu is available on wide WindowShade strips. Hold **Ctrl+Alt+Shift** and click the meter to mirror it for this session. The VU bars follow left and right output levels, including balance and mute. Widen the player to 530 pixels at 100% to reveal **BEAT**. Click it to pause or resume those two meters.
* **VIDEO/VIS** toggles the upper drawer. **Ctrl+Shift+K** opens the visualizer or closes it when active. Choose any of the [nine live styles](docs/winamp/visuals.md#live-styles) under **View → Visualizations** or click the current style name beside **Random**. Press **F11** for full screen. Use **←** and **→** to change styles and **Esc** to return to a window. Choose **MilkDrop** or **AVS** in the same menu to load a built-in effect or a [compatible local preset](docs/winamp/visuals.md#modern-silver-in-043). **CONFIG → Options → VIS BUTTON** also opens the controls. The arrow buttons cycle effects within the current group. **Random** changes the effect every 15 seconds during playback. **Detach** opens a separate window and **Dock** brings it back. **Alt+V** opens the video page even before a movie is playing. During video playback it toggles the separate video window. The TV button opens a stream address. Video supports 1×, 2× and full screen.
* **PL** and **ML** toggle the playlist and Library. Double-click either the player or playlist title bar to switch to its 25-pixel WindowShade strip. Drag the seek handle on either strip to move through a track.
* In the Library choose **Local Media → Audio** to browse artists and albums. Click column headings to sort by track count or year. Select a track to inspect its format, length and bitrate. **Clear Search** removes the text filter. **Play** starts a selection and **Enqueue** adds it to the queue. **Hide Info** frees up space for more rows. Narrow windows switch to tabs.
* **Alt+F** opens File. Move between menus with the arrow keys. **Alt+A** opens Album Art for the focused Local Media track or the playing track. Click the Library thumbnail to enlarge the cover and follow your selection. Previews use embedded pictures or nearby image files and never contact an online artwork service. During radio playback choose **View → Station Info** to see stream details and copy its address. **Ctrl+P** opens preferences.

LinxAmp renders the [Winamp Modern++ artwork and theme data](https://github.com/WACUP/Winamp-Modern-Skin/tree/14771ed2fa4960055a478f924d0a22d74dd966a8) with Qt. See the [credits and license](modern_art/README.md) and [comparison guide](docs/winamp/modern-silver.md). You can import [static `.wal` player faces](docs/winamp/modern-silver.md#static-modern-skins). Packages that require scripts are rejected before activation.

### Winamp Classic skins and windows

Open **Skins** from the top bar or press **Ctrl+Alt+W**. Select a local Winamp Classic `.wsz` archive, drop it on the player or launch `linxamp /path/to/skin.wsz`. To list skins permanently, put the archives in `$XDG_DATA_HOME/linxamp/skins/` (usually `~/.local/share/linxamp/skins/`). Choose **LinxAmp** to return to the regular interface. The skin and panels share the active audio engine, queue and settings. If the saved file disappears or fails validation, LinxAmp opens its regular interface.

Choose **Ctrl+Alt+W → Manage skins** to change the folder, rescan, preview a skin or read its author and description when available. Choose **Use skin** to apply it. **Import copy** saves a separate archive in the selected folder. Rename and Remove apply only to unchanged copies created by the manager. Removing the active copy returns to the regular layout and keeps playback running. If a custom folder goes offline, the menu uses the default folder until the chosen one returns.

To put favorite skins first, create an optional `order.txt` in the same skins folder. List one exact filename per line, including `.wsz`. Reopen the menu to see the change. The remaining skins appear alphabetically below a divider. Remove the list to restore alphabetical order.

Classic skins can supply clock digits in `NUMS_EX.BMP`, short seek bars, or volume and balance controls with the handles already drawn. The player supplies a position marker when a seek handle is missing.

On an M4A or MP4 track with no declared bitrate, the player can calculate average **kbps** from the encoded audio sample sizes. This excludes artwork, video and tags. Missing values in older caches are checked automatically. If the file supplies neither a usable sample table nor a bitrate, the display stays blank. **kHz** shows the sample rate separately.

The following skins from the Winamp Skin Museum were tested locally. The artwork remains in the original archives and is distributed separately from this repository.

* [Winamp3 Classified v5.5](https://skins.webamp.org/skin/cd251187a5e6ff54ce938d26f1f2de02/Winamp3_Classified_v5.5.wsz) by Steve Gedikian, John Slegers, PeterPan and Wildrose-Wally
* [Base 2.91](https://skins.webamp.org/skin/5e4f10275dcb1fb211d4a8b4f1bda236)
* [Winamp5 Classified v5.5](https://skins.webamp.org/skin/b0fb83cc20af3abe264291bb17fb2a13/Winamp5_Classified_v5.5.wsz) by Sven Kistner, Zarko Jovic, GuidoD and Wildrose-Wally

Right-click a title bar and choose **Layouts → Save layout** to name a window arrangement. The saved layout includes panel sizes, docking, visibility, compact state, scale and smoothing. Switching layouts keeps the current skin, queue, playback and transparency. On X11 and XWayland the app also remembers the player and floating panel positions on restart. When a screen becomes smaller it shifts the windows together where space allows. Native Wayland controls placement through the compositor.

**Reset** returns to the vertical player, equalizer and playlist. **Side by side** puts the playlist to the right of the player. The library fits below them. **Scale** selects a maximum size, subject to screen space. The native bitmap size of the main panel is 275 × 116 pixels.

| Control | Action |
| --- | --- |
| EQ or Alt+G | Show or hide the ten-band equalizer |
| PL or Alt+E | Show or hide the queue editor |
| Lightning bolt or Alt+L | Show or hide the media library |
| Thinger in the panel menu | Show the module shortcuts |
| Drag the main title | Move the attached panels together |
| Drag any free part of a secondary title bar | Move the panel away to detach it. Release when the small arrow points to the edge you want to join |
| Ctrl + drag a secondary title bar | Dock while keeping the dragged panel’s size and the chosen offset on X11 and XWayland |
| Shift + drag a secondary title bar | Move freely without snapping |
| Up arrow at the left of a floating title | Return that panel to the group |
| Ctrl+Shift+D or Dock all | Reattach the panels and keep their layout and sizes |
| Double-click a detached title or choose Dock | Rejoin the group |
| Double-click an attached title | Collapse that panel to a narrow strip or expand it |
| Alt+W or Main window | Hide the main player and keep open tools in place. Press Alt+W in a tool, select Main window in its menu or click the tray icon to bring it back. With no open tools, use the usual minimize behavior |
| Ctrl+W | Collapse or expand the main player |
| Drag the right edge, lower edge or lower-right corner | Resize that module |
| Double-click the lower-right corner | Restore that module’s default size |
| Ctrl + mouse wheel on the player | Change the scale of the group |
| J or F3 | Open a separate queue search without moving any panels. Type words in any order, use ↑ or ↓ for one row or Page Up and Page Down for a page, then press Enter to play. Esc dismisses it |
| # followed by a row number in the J search | Go directly to that queue entry, including a duplicate |
| Ctrl+Enter in the J search | Move the result after the playing track without stopping playback |
| Ctrl+F | Focus the search field in the media library |
| Ctrl+A, Shift+F10 in the playlist editor | Select the whole queue, open the row menu |

In the classic queue search, **Enter** and **Ctrl+Enter** also work while the player is still looking for the first match. Editing the query or closing the dialog cancels the pending action. If there are no matches, playback continues unchanged.

Search results update as tracks arrive and titles load. Appending tracks keeps the selected queue entry, including its exact occurrence among duplicates. A queue change while waiting for the first result cancels the pending command.

During a drag, a small arrow in the skin’s colors marks each edge that will join. The arrows disappear on release or cancellation. On X11 and XWayland, reopening a detached panel brings it forward. If other panels completely cover its saved position, LinxAmp looks for free space on the same display.

**0.5.1** · Drag a panel above or below another to center it. The player corrects a horizontal offset of up to 10% of the target panel’s width, measured between the two centers. For example, a 500-pixel target allows 50 pixels to either side. When docking on the left or right, the top edges line up if their vertical offset is at most 10% of the target height. This also works with **Keep size when docking**. Hold **Ctrl** for manual placement. **Shift** still lets you move freely.

**Scale → Module scale** lets you choose a separate percentage for the EQ, Queue, Library or Thinger. **Follow player scale** restores linked zoom. **On screen** shows the rendered percentage while the check mark preserves your choice, even when a small display temporarily limits the group. Turn on **Layouts → Keep size when docking** to keep list views from stretching along an edge. On X11 and XWayland press **Esc** during a title drag to cancel.

Use **Layouts** to enable dragging from unused areas or dim inactive titles. **Classic controls** switches hints, the vertical shortcut bar, title numbering and opening playlist menus on press. **Always on top** applies to the main player and its detached tools on X11 and XWayland.

**Layouts → Align panels** lines up the docked modules. In side-by-side mode the playlist follows the height of the player stack and the library spans both columns. In a vertical stack the panels share a width. Toggle alignment off to return to the previous split and sizes. Manually resizing an attached panel or dropping it on a new edge resumes independent placement from the visible layout. Floating tools retain their own sizes. **Side by side** switches between the aligned arrangements.

The active skin or custom palette also sets the colors of the menus, search, settings, library and docking controls. On X11 and XWayland, new dialogs prefer the free space beside the player and the library prefers the area below. The window manager handles placement on native Wayland.

The player, equalizer and Thinger keep their aspect ratios. The playlist and library can grow in either direction. LinxAmp remembers the sizes, order and arrangement of attached panels. If a group is too large, it scales to fit the screen. On X11 and XWayland the module follows the pointer. Bring an edge within the distance set by **Layouts → Snap distance**. The default is 18 logical pixels. A line in the current accent color marks the destination. The playlist and library can stretch to the height or width of the highlighted edge, including the combined edge of adjacent panels. The EQ and Thinger keep their own scale beside a list. A default EQ can still align with the player alone. Minimum sizes and screen limits still apply. You can resize each panel independently afterwards. Hold Shift to move without snapping. Dropping the pointer directly over a panel also works. Drop in the middle to stack below.

The first load of an older custom layout repairs a specific docking error. If a proportional EQ or Thinger above 400% exactly shares a dimension with a saved playlist or library, LinxAmp restores the tool to the player scale. A deliberate resize after that first load is retained. Double-click the lower-right grip to reset an individual panel.

On a Wayland desktop with a local X display, launching LinxAmp with a saved skin or a single `.wsz` argument prefers the Qt XCB backend through XWayland when available. This choice applies to that LinxAmp process and leaves desktop settings intact. An explicit `QT_QPA_PLATFORM` takes precedence. With native Wayland, drag the title onto the target panel itself. The compositor handles free movement and does not provide the global positions used for edge proximity. Switching skins while running keeps the current backend.

**Scale → Smooth graphics** draws scalable versions of Base 2.91, Winamp3 Classified and Winamp5 Classified. Frames, controls, displays, EQ and playlist graphics are drawn at display resolution. These versions approximate the original artwork and keep its control positions. Recognition uses the Main.bmp checksum. Other skins use filtered bitmap scaling. Turn smoothing off for the original pixel artwork. The main title remains LinxAmp in both modes, even in compact view.

The playlist editor shows the live queue while the library browses other collections. If showing the library would move or resize other panels, it opens separately. This applies to the lightning bolt, Ctrl+F, Alt+L, Alt+P and Ctrl+H. Drag the library title onto another panel to dock it. In the floating search box, Esc clears the text and Esc on an empty field closes the library. Double-click a track to play it. Right-click a track to play it next, toggle its favorite status, reorder the selection or add the selection to a named playlist. Use Ctrl or Shift to select several rows, drag to move them, or use the bottom buttons to add, remove, select, open and save lists. The default classic display combines artist and title and shows duration when known. **Columns** in the panel menu also applies to the classic editor. A track with no data in the selected fields falls back to its title or filename.

Click the time for remaining time, or the analyzer for waveform and spectrum. Drag an EQ slider to change its gain and double-click to reset. **Presets → Settings** opens the full equalizer. With **Auto EQ** enabled, changing gains saves the curve for that file or stream. Starting it again recalls the saved curve. Switching Auto EQ off retains saved curves and stops automatic updates.

The reader loads bitmap sheets, colours and region data from local ZIP archives. It never extracts executable content. Partial skins missing required sheets and Winamp Modern XML skins are unsupported. The library and Thinger use LinxAmp controls inside the skin's generic frame. The desktop compositor controls the placement of detached windows, particularly on Wayland. LinxAmp remembers which windows were detached and collapsed.

### Video

Right-click the video or press **Shift+F10** in its window to see playback controls and the available audio and subtitle tracks. The main menu also has a **Video** submenu during video playback. Press **A** to cycle audio tracks and **T** to cycle embedded subtitles, including **Off**. A brief label identifies your selection. Changes made while paused take effect on resume. The next subtitle appears when the decoder delivers its next cue. Available languages and formats depend on the file and installed plugins.

Choose **Load subtitles** to open a UTF-8 SRT or WebVTT file. Use **Subtitle delay** to adjust the timing. Move the pointer in full screen to show the [playback controls](docs/winamp/video.md#070-video-controls).

Double-click the video or press **F** to toggle full screen. **Escape** restores the previous window state. **Alt+V** hides or shows the video without stopping playback. While paused, use the left and right arrows to preview another position.

### Equalizer and Windows presets

**0.5.1** · In Classic and Modern Silver, hover over a band, its label or the preamp to see its gain. Turn the wheel for **0.5 dB** steps or hold **Shift** for **0.1 dB** steps. **Ctrl+wheel** still zooms the panel. Double-click a slider to reset it to zero.

In Modern Silver, a colored mark highlights the band you’re adjusting. The line above **ON** shows the gain, then returns to the active preset or **Custom**. Click the name or **PRESETS** to open the menu. Hover over either to read the full name. If two presets have the same curve, the player remembers which one you selected after a restart.

Press **Alt+G** to choose Classic or ISO frequencies. The ten center frequencies in each layout follow the [Winamp playback settings](https://support.winamp.com/winamp-desktop-player-for-windows). Adjust sliders with the arrow keys in 0.1 dB steps or enter a value from −12 to +12 in the field above a slider. Double-click a slider to reset that band. The balance control always follows physical left and right.

**50 built-in presets** are available in either frequency layout. Open **EQ → Browse presets** using the filter button next to the preset list. In Classic, click **PRESETS** on the EQ panel. The current preset has a check mark and its group appears in bold. **Flat** resets all eleven controls to 0 dB. **My presets** appears when you save or import a curve. Browsing a group leaves the sound alone until you choose an entry.

| Group | Presets |
| --- | --- |
| Bass and treble | Bass +, Full Bass, Full Bass & Treble, Full Treble, Bass Cut, Treble Cut, Warm, Soft |
| Rock and blues | Rock, Classic Rock, Soft Rock, Alternative, Metal, Acoustic, Blues |
| Dance and electronic | Electronic, Club, Dance, Deep House, Techno, Trance, Drum & Bass, Dubstep, Synthwave |
| Pop and rhythm | Pop, R&B, Hip-Hop, Soul, Funk, Reggae, Ska, Latin |
| Jazz and live music | Jazz, Classical, Piano, Large Hall, Live, Party |
| Voice and film | Podcast, Clear Vocals, Audiobook, Dialogue, Cinema |
| Speakers and headphones | Headphones, Laptop Speakers, Small Speakers, Car, Late Night, Low Volume |

Try **Deep House** for stronger bass, **Clear Vocals** for voice or **Late Night** for gentler lows and highs. The names describe tonal choices. **Large Hall** only adjusts EQ. It adds no reverb. All 50 built-in presets set **Preamp** to **0.0 dB**. Saved and imported presets keep their own preamp settings. Changing Classic to ISO moves the center frequencies while keeping the slider positions. Use **Enabled** to compare with the original sound.

If a new built-in shares a name with one of your saved curves, LinxAmp keeps your curve under the next available numbered name, for example **Deep House (2)**. When **Auto EQ** is on, selecting a preset also saves those gains for the current file or station.

Use the equalizer menu to import EQF files or a Winamp.q1 library. Importing adds presets without changing playback and gives repeated names a numbered suffix. Select a preset to hear it. Export writes the current curve to a single EQF. The [EQF format](https://www.npmjs.com/package/winamp-eqf) has 64 positions per control. Export rounds to the nearest supported position and uses UTF-8 for names. Older software may display non-ASCII names differently. The file stores the slider settings, so choose the matching frequency layout in the other player.

### ReplayGain

Open **Settings** with **Ctrl+P** and choose **Track** to level individual songs or **Album** to preserve volume differences within an album. ReplayGain starts **Off**. Saving changes updates playback, including both tracks during a crossfade. The format line shows the applied adjustment in dB and the source of the adjustment. LinxAmp reads existing tags during playback. Use [Scan ReplayGain](#audio-tools) to measure files and review new tags before saving them.

If the selected gain is missing, LinxAmp tries the other type unless **Use only the selected gain type** is checked. For each type, R128 takes priority over ReplayGain and includes a +5 dB reference adjustment. **Untagged** sets the fallback level (−6 dB by default). **Preamp** adds the same offset to tagged and untagged sources, including streams. Both controls accept −12 to +12 dB.

**Prevent clipping** limits gain using the peak tag for the chosen type. Without a peak tag, it prevents boosts above 0 dB. The equalizer, its separate preamp and the output limiter follow ReplayGain. The master volume and mute remain independent.

### Internet radio

HLS manifests use GStreamer's `playbin3` and `hlsdemux2` when available. URLs without a playlist extension can still use this path when GStreamer identifies HLS. Adaptive streams use the default track selection. Local videos and ordinary HTTP files keep the classic audio and subtitle controls.

Press **Ctrl+L** to play an HTTP or HTTPS URL. Stations that send ICY metadata can supply a name, genre, artist and current title. The queue keeps the station name for the session. Track details also appear in desktop media controls.

LinxAmp allows 12 seconds without progress while connecting or when playback stalls on ICY and live HLS stations with a moving time window. Each new high in startup buffering gives the connection more time. After a temporary failure the player can reconnect up to three times, waiting one, two and four seconds. A longer HTTP retry hint can extend the wait to a minute. Thirty seconds of playback restores the retry allowance.

Pause suspends recovery and resuming gives playback a fresh timeout. Stop or changing tracks cancels recovery. Disable **Reconnect to interrupted streams** in Settings to turn off player retries. GStreamer can also retry individual downloads. LinxAmp requests increasing delays where the installed HLS plugin supports them. Ordinary HTTP files and HLS playlists with an end marker finish normally.

When the queue advances automatically to a named station that fails before playback, LinxAmp shows the station name and tries the next entry after any retries. At a station failure it stops after three consecutive failed starts or one pass through the queue, whichever comes first. Choosing a station manually, repeating a single track or losing an already playing station keeps the selection on that station if recovery fails. The playlist stays intact.

### File details and cover art

Select a track and press **Alt+3**. Edit title, artist, album, album artist, genre, date, track number and disc number on MP3, FLAC, M4A/M4B, Ogg Vorbis and Opus files. Other formats open in a read-only view. Search includes album artist, genre and date.

LinxAmp writes edits to a temporary copy beside the original, reads back the changed fields, checks for intervening file changes and replaces the file on success. This needs enough free space for a copy. Editing a symbolic link updates its target. Replacing a file leaves other hard links on the previous version.

Embedded front covers take priority over other embedded pictures. For an external picture, use the same base name as the song or name it cover, folder or front with a JPEG or PNG extension. Previews decode in the background. LinxAmp limits cover data to 16 MiB and previews to 48 megapixels of source image data.

## Playlist editing and requests

Right-click a queue row or press **Shift+F10**. In Classic you can also use **Misc** at the bottom of the playlist. The Classic editor always acts on the live queue, even when the Library shows another list.

* **Edit entry** changes the display title or path for one occurrence. Clear the title to follow the source again. A relative path starts in `~/Music`. Changing the path of the playing row stops it. Title edits leave playback, file tags and other playlists alone.
* **Refresh metadata** rereads the selected local files in the background. All copies of each file share the refreshed tags and duration. Their own display titles take precedence.
* **Review duplicates** compares exact paths and URLs across the entire list. It keeps the first copy and initially leaves the current row unchecked. **Review missing files** skips streams and folders it cannot verify. Check the preview and choose **Remove** to remove only checked rows. Both commands leave media files on disk.
* **Sort by** offers display title, filename, or folder and filename. Equal keys keep their order. A filtered table rearranges only visible positions.
* **Ctrl+Shift+J** opens Jump to track in both layouts. Type `#857` or search by words. Choose **Show in playlist** to reveal that exact row without playing it. In Classic, **J** and **F3** also open the dialog.

### One-off requests

Choose **Request** in the queue or Jump to track. You can also use **Alt+click**. A number such as **[2]** means the second pending request. If A is playing in a list of A, B and C, requesting C plays A, C, B. The playlist stays in its original order. Shuffle resumes its previous order too. **Repeat track** holds requests until you press Next or change repeat mode.

Open **Requests** to move a choice up or down, remove it, or clear all pending choices. The dialog also lets you enable middle-click and assign **Q** to requests in the queue and search results. By default **Q** runs **Play next**, which moves the selection after the current track. On Xfce the window manager may use Alt+click to move windows. Use the menu, the Request button or either optional binding.

Pending requests normally last for the current session. Replacing the playlist clears them unless you enable **Keep matching requests when replacing the playlist**. A row is retained only when its path or URL occurs the same number of times in both lists. The second copy maps to the second copy.

**0.5.2**

* In **Requests**, choose **Save as…** to keep an independent copy. **Favorite** puts it at the top of the list. Choose **Load** to replace pending requests with matching rows from the current playlist. The player reports skipped entries. If nothing matches, it leaves your pending requests intact.
* **Load on startup** is off by default. Choose a saved name to restore matching requests when the app opens. This leaves playback stopped. Deleting a saved copy also clears its startup preference.
* Right-click a Library or playlist selection and open **Requests** to put it first, put it last or play it now. Use **Request results** in the Smart View menu for all visible results. LinxAmp reuses matching rows and appends any additional copies to the queue. The source view stays open.
* While **Requests** is open, it checks local files in the background. Select a row marked **Missing** and choose **Locate file** to update references, including saved requests. Unavailable drives and streams stay unmarked.

## Saved playlists

**0.5.2** · Choose **Import playlist folder** to scan a folder and its subfolders. The preview shows each playlist’s relative path, track count and a total of skipped files. Leave only the lists you want checked, then choose **Import playlists**. Cancel closes the preview without saving anything. The scan skips symbolic links and empty or unreadable lists. Playback and the queue stay intact.

Use **Ctrl+N** to create a named playlist or the three-dot list menu to save the current queue. Right-click a selection in any collection and choose **Add to playlist**. The Playlists tab accepts file drops, including existing M3U and PLS files. Select a saved name to browse or edit it without interrupting playback. Play starts a copy of that playlist, so reordering or deleting the saved copy leaves the current queue and original files intact. Use the playlist menu to rename, delete, or export. Names may contain Unicode and are unique regardless of case.

The regular profile writes an M3U8 copy to `~/Music` when you create, import or edit a named playlist. For example, **Night** becomes `~/Music/Night.m3u8`. The app updates its own copy in the background. If another file already has that name or you edit the copy elsewhere, the player picks a free name such as `Night (2).m3u8`. Renaming or deleting a list in the player leaves previous files on disk. Existing lists get a copy on their next edit. The preview profile keeps its lists separate.

Copies can contain private station URLs and local paths. Check the contents before sharing or syncing them. The player keeps settings, the current session, metadata and its saved playlist data in the private profile. If the Music folder is unavailable, you can still access the playlist in the player and export it elsewhere.

### Exporting playlists

While a search or country filter is active, use the three-dot menu beside Search and choose **Save results as playlist** to create a separate named copy. It preserves the order and duplicate entries. **Save playlist** (Ctrl+S) exports the entire collection to disk.

Sorting, moving and dragging filtered tracks rearranges only the matching positions. Hidden entries stay in place. **Remove results** asks for confirmation with the number of entries to remove and the size of the full list. If the collection changes while the question is open, LinxAmp cancels the removal.

Keep an exported playlist in the folder above your albums. LinxAmp writes relative paths for tracks in that folder and its subfolders so that you can move them together. Tracks outside the folder keep absolute paths. M3U, M3U8, PLS and XSPF exports include available titles and durations. Finish the initial library scan before exporting if you want all the available metadata.

Export runs in the background using a snapshot of the list and the available metadata. You can keep listening and rearrange tracks while the file is written. LinxAmp checks for changes to the destination before replacing it and waits for an active export when quitting.

On import, LinxAmp reads station names from M3U and M3U8 `#EXTINF` lines, PLS `TitleN` fields, XSPF and ASX titles, B4S names and WPL media titles. The most recently imported nonempty name for a URL applies across collections. You can search for it without opening a connection. Local files still use their own tags. The active session file retains an imported station name while a saved collection or history references its URL. The backup may contain earlier entries.

An [XSPF track](https://xspf.org/spec) or [ASX entry](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/wmp/ref-element) can list several locations for the same recording. LinxAmp keeps one row and selects the first existing file or well-formed HTTP(S) address. It makes no network requests during import. It also resolves inherited XSPF `xml:base` paths. If every local alternative is missing, you can still locate the first one manually.

For filenames with line breaks or trailing spaces, use XSPF to exchange playlists with other players. LinxAmp can also move these files with an M3U or PLS playlist by writing an escaped relative `file:./` location. Other players may interpret this differently.

### Moving music from Windows

Keep the music folders beside the playlist. When a Windows drive or share is missing, LinxAmp tries progressively shorter folder suffixes under the playlist directory. It accepts backslashes, UTF-16 lists with a byte order mark, and common Windows encodings. Ambiguous case-insensitive matches stay unresolved. Right-click a missing track and choose **Locate file** to update its references across LinxAmp. This preserves duplicates and does not change the original playlist or music files.

The [Winamp format list](https://support.winamp.com/winamp-desktop-player-for-windows) and [XSPF specification](https://xspf.org/spec) guided interoperability. XML import reads media locations. It does not interpret scripts, timing directives, DRM or all vendor extensions.

## Familiar controls

| Keys | Action |
| --- | --- |
| Z, X, C, V, B | Previous, play, pause/resume, stop, next |
| Space, S, R | Play/pause, shuffle, cycle repeat |
| Left, Right | Seek five seconds |
| Up, Down | Volume, or row navigation when the table has focus |
| Shift+↑, Shift+↓ | Extend or shrink a track selection one row at a time. Hold the arrow to scroll. Classic uses the current track when nothing is selected. |
| J or F3, Ctrl+J, Ctrl+T | Search the queue, jump to a time, show remaining time |
| L, Shift+L, Ctrl+L | Open files, folder, stream |
| Alt+E, Alt+L, Alt+P, Ctrl+H | Queue, library, playlists, history |
| Alt+G, Alt+3, Alt+V | Equalizer, file tags, video window |
| Ctrl+V, Shift+V | Stop after the current track, fade out and stop |
| Ctrl+Shift+J, Alt+click | Open Jump to track, toggle a request in the queue or results |
| Q, Del, Shift+F10 | Play selection next (or toggle requests when enabled), remove from list, open the row menu |
| Ctrl+I, Ctrl+Del | Invert visible selection, keep selected visible tracks after confirmation |
| Ctrl+R, Ctrl+Shift+R | Reverse or randomize visible tracks in the queue or named playlist |
| Keypad 1 and 3 | Jump ten queue positions backward or forward |
| Ctrl+W, Ctrl+P, F1 | Compact view, settings, all shortcuts |

While playing a seekable track, X restarts it. In Search, use Up or Down to focus the last or first result and Enter to play. Ctrl+V pastes into text fields. Search and table navigation follow the [playlist keyboard reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/) and [queue controls](https://winampheritage.com/help).

## Verify

On a Debian or Ubuntu test machine with the dependencies listed below, run `./verify.py` from the checkout. Use `./verify.py --skin /path/to/skin.wsz` to include a separate run with classic windows. Run as a regular user. Allow about ten minutes for the parallel playback tests. Add `--quick` for two-minute playback scenarios. Quick mode keeps the unit, package and desktop checks and the same 30 view changes. These checks can take longer than the playback scenarios.

For Xfce, add `--xfce` or run `./test-xfce.sh` separately. This needs `xfwm4`, `xfconf`, `xfce4-panel`, `xdotool`, `xvfb` and `xauth`. The test opens a private X11 display, session bus and profile. It launches the desktop entry, checks theme and transparency changes, clicks all three tray buttons and pauses and resumes through the menu. It types into search before and after restoring the player. The hidden player must stay hidden on a brief panel restart and reappear if the panel stays gone. Use `./verify.py --xfce --skin /path/to/skin.wsz` to test detached windows too.

For an end-to-end output check, add `--pipewire` or run `./test-pipewire.sh` separately. On Ubuntu this uses `bubblewrap`, `pipewire`, `pipewire-pulse`, `wireplumber`, `pulseaudio-utils` and `gstreamer1.0-pulseaudio`. Bubblewrap must support unprivileged user namespaces. The test starts its own sound server with no access to the desktop session or physical audio devices. It measures two generated tones on a virtual output, checking volume, mute, stereo balance, pause, hidden playback, both sides of a crossfade and a fade to silence. It cannot verify speakers, Bluetooth behavior or a particular sound card.

Each run of `./verify.py` saves logs and a fresh Debian package under `.build/verify-*/`. The command checks the package checksum and tests installation in temporary mounts. It returns a nonzero exit code for failed commands, skipped unit tests, timeouts or incomplete playback reports. Mixed runs must play all nine formats, pause and seek. Each radio run must encounter a simulated HTTP outage and continue playing. For performance measurements, run one scenario at a time.

The terminal shows each result and its elapsed time. The same directory contains `results.jsonl`, one JSON record per completed check with its name, status, elapsed seconds, log filename and failure reason. Completed records survive an interruption. Check the command's final exit code to confirm the entire run finished.

To run individual checks, choose from the following commands.

```sh
python3 -m unittest discover -v
./test-install.sh
./test-mpris.sh
./test-tray.py
dbus-run-session -- ./soak.py --seconds 120
dbus-run-session -- ./soak.py --mixed --seconds 600
dbus-run-session -- ./soak.py --mixed --background --seconds 600
dbus-run-session -- ./soak.py --mixed --cycle-ui 20 --seconds 600
dbus-run-session -- ./soak.py --icy --seconds 120
dbus-run-session -- ./soak.py --hls --seconds 120
```

Tests use temporary profiles and silent audio sinks. Container checks generate 34 short audio and video samples with FFmpeg, check a separate audio-only ASF file and decode an empty MOD pattern. No APE encoder is required or tested. Signal checks measure both stereo channels after processing, including ±6 dB at each of the ten marked frequencies, mute, balance, preamp and peak limiting. Loopback radio tests verify recovery and check that Stop cancels a pending ICY or HLS reconnection. The MPRIS script uses a private D-Bus session to test controls and second-instance forwarding.

The duration test reports playback progress, resident memory, open file descriptors, process and GUI thread CPU use as percentages of one core, and the largest timer delay in each reporting interval. Run it with `--seconds 86400` for a full day. Add `--mixed` to cycle through eight audio formats and an MP4 video, seek within each file, pause and resume overlaps and check the combined master gain. The temporary clips use the bundled demo. Headless Qt may report missing desktop capabilities during the tests.

Use `--background` to measure a hidden player or `--cycle-ui 20` to switch views every 20 seconds during playback. Supply a local skin with `--skin /path/to/skin.wsz` to include classic, shaded and detached windows in the cycle. The test checks that each switch keeps the current decoder.

The two radio tests serve the bundled demo on a temporary loopback port. `--icy` changes the track title and disconnects every 45 seconds. The next request receives an HTTP 503 with a retry delay. `--hls` runs a live FFmpeg playlist and makes the manifest unavailable for four seconds each minute. Both report HTTP responses and player recoveries. A plugin can recover a download internally without restarting the player. Check the process exit code as well as the final JSON record.

After building the package, `./packaging/test-deb.sh` can verify installation or upgrade, launching, switching while playing, removal and recovery. Run it as a regular user on a Debian or Ubuntu host with the runtime dependencies installed, Bash, GDBus and Bubblewrap with temporary overlay support. It copies the local dpkg database into temporary storage, uses a private session bus and skips package triggers. It does not update the host package or your real profile.

To exercise the upgrade from LinuxWinamp 0.5.2 to LinxAmp 1.0.0, pass the newly built package and a trusted copy of the previous release as the two arguments. The test creates a profile with 5,000 named stations, a duplicate queue item, a non-ASCII path and saved preferences. It verifies existing fields, tests ratings, Smart Views and playback requests, checks icon rendering and opens the saved profile again.

```sh
./packaging/test-deb.sh .build/release/linxamp_1.0.0_all.deb ~/Downloads/linuxwinamp_0.5.2_all.deb
```

The installation test uses a temporary home and a private session bus to verify the launcher, file associations and command-line playlist import. The tray test is part of `./verify.py` and requires `gir1.2-dbusmenu-glib-0.4`, `xvfb` and `xauth`. It runs a test indicator host and player with a private D-Bus, virtual X display, disposable profile and silent playback.

## Scope and credits

The [Winamp desktop guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [keyboard reference](https://www.mywinamp.com/winamp-shortcuts/) informed the workflows. LinxAmp uses [GStreamer playbin](https://gstreamer.freedesktop.org/documentation/playback/playbin.html) and the [MPRIS player interface](https://specifications.freedesktop.org/mpris/latest/Player_Interface.html). Available codecs depend on the installed plugins.

LinxAmp supports a [subset of MilkDrop and AVS presets](docs/winamp/visuals.md#modern-silver-in-043). Windows DLLs, external AVS components and MilkDrop shaders are unsupported. Portable transfers require a mounted folder. CD ripping and burning, MTP and proprietary device databases remain outside this version. Global shortcut handling and translucent backgrounds vary by desktop. There is no compositor blur requirement.

The bundled demo is an original Sound-generated track. The toolbar uses Lucide icons under the [included license](https://github.com/gabriel-moisa/LinxAmp/blob/main/icons/LICENSE).

### Development build maintenance

Settings → Check for updates now works independently of startup checks. Expand details to review the release notes. Installation requires separate approval. To recover a Git checkout updated by this utility, close the player and run `./update.py --rollback` in the checkout. This opens a recovery branch. Return with `git switch -`.

Close the player before backup or restore. Snapshots contain LinxAmp XDG configuration and data, including private paths and URLs. External media files are excluded. Protect the archive and restore only your own trusted backups. Restore retains the old directories alongside the new ones with a `.before-…` suffix.

```sh
linxamp --diagnostics
linxamp --backup-profile "$HOME/LinxAmp.zip"
linxamp --restore-profile "$HOME/LinxAmp.zip"
```
