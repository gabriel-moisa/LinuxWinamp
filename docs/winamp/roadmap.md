# LinxAmp release checklist

[Winamp feature inventory](README.md) · [Window controls](window-preview.md) · [Keyboard shortcuts](shortcuts.md)

**[1.0.0 candidate](#100-candidate)** · [Proposed milestones](#proposed-milestones) · [AppImage and Flatpak](#appimage-and-flatpak)

**[0.7.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.1)** · [Startup updates and launcher icons](#071--startup-updates-and-launcher-icons)

**[0.7.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.0)** · [Playback and desktop tools](#070--playback-and-desktop-tools)

**[0.6.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.6.0)** · [LinxAmp and full-screen visualizations](#060--linxamp-and-full-screen-visualizations)

**[0.5.2](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.2)** · [Saved requests and playlist imports](#052--saved-requests-and-playlist-imports)

**[0.5.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.1)** · [Docking and equalizer controls](#051--docking-and-equalizer-controls)

**[0.5.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.0)** · [Interface clarity, metadata and audio tools](#050--interface-clarity-metadata-and-audio-tools)

**[0.4.5](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.4.5)** · [Audio associations and Modern Silver details](#045--audio-associations-and-modern-silver-details)

**0.4.3 adds [visualizations and album art](#043--visualizations-and-album-art).** Try the nine built-in presets from View → Visualizations.

**0.4.2 includes [Modern Silver](../../README.md#modern-silver).** Choose the built-in skin from Ctrl+Alt+W.

**0.4.1 adds [Classic windows and skin management](#041--windows-menus-and-skins).** See the [window guide](window-preview.md) and [coverage](README.md#041-classic-windows-and-skins).

**0.4.0 implements all 14 playlist and request checks.** See the [usage guide](../../README.md#playlist-editing-and-requests) and [tests](README.md#040-playlist-editing-and-requests).

A checked box means the change is implemented in the project.

## 0.3.2 · Classic windows and radio playlist copies

- [x] Inset the silver title buttons on the player, EQ, playlist, Library and Thinger. At 125% zoom the close target leaves six pixels of space at the right edge.
- [x] Keep hover, press, tint and inactive title effects inside the rounded frame. Preserve the original button positions in bitmap mode.
- [x] Leave room for the Dock button before the title of a detached, compact playlist.
- [x] Make selected tracks visible when a Classic skin gives both rows the same background or hides both text colors on the selection. Leave the original archive and custom themes intact.
- [x] Load Classic skins with alternate clock digits, short sliders and UTF-16 playlist colors. Keep favorite skins first with an optional [menu order file](../../README.md#winamp-classic-skins-and-windows).
- [x] Refresh station titles in affected playlist copies under `~/Music` when reimporting the same stream URLs. Preserve manual edits and unrelated playlists.

To check the patch, try **Ctrl+Alt+W** and switch skins while playing. Detach the EQ, fold it, restore it and dock it beside a tall playlist. Check the right edge of each button at 100%, 125% and 200%. Press a button, move outside it and release. Nothing should activate.

## 0.4.0 · Playlist editing and requests

These are the 14 items marked **Next** in the [Playlist Editor inventory](queue.md). Both interfaces keep repeated occurrences independent through selection, editing, sorting and requests.

### 1. Review and edit entries

- [x] **EDIT-10** Preview missing local files before removing entries. Skip streams and unavailable drives.
- [x] **EDIT-11** Preview duplicates, keep the first by default and identify the playing copy. Removing rows must leave the files on disk.
- [x] **EDIT-14** Edit one entry’s display title or path without changing file tags or other playlists.
- [x] **EDIT-15** Reread tags and duration for selected tracks without interrupting playback.

### 2. Sort and find tracks

- [x] **EDIT-19** Sort by displayed title. Keep equal titles in their original order.
- [x] **EDIT-20** Sort by filename, even if the embedded title differs.
- [x] **EDIT-21** Sort by folder and filename. Keep the playing occurrence and selection through every sort.
- [x] **JUMP-06** Add **Show in playlist** to Jump to File. Reveal and select the exact result without starting playback.

### 3. Play requests without rearranging the list

- [x] **REQ-01** Maintain a separate list of one-off requests.
- [x] **REQ-02** Toggle a request by Alt-click or an optional Q binding. Keep **Q → Play next** as the default.
- [x] **REQ-03** Show request numbers in the playlist and search results.
- [x] **REQ-04** Reorder, remove and clear pending requests while the current track keeps playing.
- [x] **REQ-05** Return to the expected next track, including in shuffle mode or if that track was removed.
- [x] **REQ-06** Clear requests when replacing a playlist by default. Allow an explicit option to retain matches that can be identified safely.

**Playback example** · With A, B and C in the playlist, request C while A plays. The listener hears A, C, B. The editor still shows A, B, C. Repeat with a duplicate C, Stop after current, a manual skip and an unavailable file. See the [request model](queue.md#proposed-queue-model).

## 0.4.1 · Windows, menus and skins

- [x] **SKIN-03, SKIN-05, SKIN-06** Choose a skin folder, preview a Classic skin and show its author when available. Support renaming and removing managed copies. Switch away from an active skin before removal and preserve the source archive.
- [x] **CLASSIC-03, CLASSIC-04** Improve the Library and Thinger frames. Match mouse targets to visible edges on shaped skins, including compact and detached panels.
- [x] **CLASSIC-07** Keep long titles and Unicode text legible. Test Romanian diacritics, missing glyphs and narrow panels.
- [x] **WIN-10** Allow the player to hide independently of its tools. Provide a way back from the tray, keyboard and a visible module.
- [x] Check menu labels, shortcut hints, selected states and button feedback across docked and detached panels at fractional scale.
- [x] Recover missing audio bitrate from MP4 sample sizes, including Apple Lossless in M4A. Keep the final digit visible for high bitrates and sample rates.

**Regression checks** · The [existing window options](window-preview.md#menus-and-gestures) already include separate module scales and adjustable snapping. Retest a 125% player with a 167% EQ, docking from each edge, saving and reloading the layout, changing monitors and restoring all five windows from the Xfce tray after a panel restart. Check that the EQ stays visible and the docking marker disappears on release or cancellation.

## 0.4.2 · Modern Silver

- [x] Add a built-in scalable player with a persistent preview and three opt-in window arrangements. Reuse playback, saved scales and docking. [Player tests](../../test_modern_silver.py)
- [x] Connect the player, playlist and Library menu bars to existing actions. Test keyboard and mouse navigation with translated labels. [Menu tests](../../test_modern_menus.py)
- [x] Keep the blue playlist scroll thumb aligned with its rows through zoom and resizing. [Playlist tests](../../test_modern_playlist.py)
- [x] Connect eleven EQ sliders, balance, presets, crossfade and color controls. [EQ tests](../../test_modern_eq.py)
- [x] Add a responsive navigation tree for media filters, Smart Views and collections. [Library tests](../../test_modern_library.py)
- [x] Expand the analyzer, embed video and detach or rejoin the picture during playback. Preserve the active decoder.
- [x] Draw the 354 × 164 face and the 25-pixel WindowShade strips using the [bundled artwork](../../modern_art/README.md). [Compact controls](../../test_modern_shade.py)
- [x] Use separate CONFIG visibility and EQ processing controls. Restore 0.0 dB preamp for all built-in curves. [Audio tests](../../test_equalizer.py)
- [x] Apply 66 color variants to the controls, playlist and Library. Keep custom palettes and the original colors available.
- [x] Show live station metadata and allow copying the current stream address. [Station Info tests](../../test_modern_station.py)
- [x] Add stereo VU, selectable LCD modes, peak markers and the wide BEAT display. Stop capturing samples when hidden. [Meter tests](../../test_modern_lcd.py)
- [x] Match the blue preset chooser, keep keyboard controls and load the selected curve by name. [Preset dialog tests](../../test_modern_tools.py)
- [x] Drive Aurora from live audio and fit the video controls into the narrow drawer. [Visualizer and video tests](../../test_modern_vis.py)

The [comparison guide](modern-silver.md) tracks differences from the Windows screenshots, including plugin and service pages.

## 0.4.3 · Visualizations and album art

- [x] Load and save examples for a [documented subset of MilkDrop and AVS](visuals.md#modern-silver-in-043). Reject unsupported presets before changing the current effect. [Preset tests](../../test_modern_presets.py) and [AVS tests](../../test_modern_avs.py)
- [x] Share live audio between the LCD, drawer, detached window and full screen. Keep video in place while changing detached presets.
- [x] Adjust analyzer and VU speeds, scope styles and mirroring in the [player](../../test_modern_lcd.py) and [wide WindowShade](../../test_modern_shade.py). Connect the [Options drawer](../../test_modern_eq.py) scroll arrows and VIS BUTTON.
- [x] Refresh the [Library icons and selected-track thumbnail](../../test_modern_library.py). Open [resizable Album Art](../../test_modern_tools.py) without starting playback or fetching remote images.

## 0.4.4 · Desktop integration

- [x] **SHELL-02, INSTALL-05** Offer [file associations](../../README.md#commands-and-file-associations) once per desktop profile and from Settings. Show current apps. Start with empty boxes and require explicit confirmation for the selected formats.
- [x] **SHELL-03** Leave defaults alone on install, dismissal and subsequent launches. Respect a later choice of another player. [Dialog tests](../../test_associations.py) · [File manager launch tests](../../test-install.sh)

## 0.4.5 · Audio associations and Modern Silver details

- [x] Suggest 11 common audio rows on first launch, leaving video and playlists unchecked. Apply only after **Set as default**. Keep the existing desktop choices on upgrade or dismissal. [Desktop guide](desktop.md#launching-and-file-associations)
- [x] Let users click format and group names. Keep the expand arrow separate. Add **Common audio** in Settings and on first launch. [Chooser tests](../../test_associations.py)
- [x] Match the bottom edge of the player to the selected color theme. Place CONFIG behind the curved opening. Shape the lower corners of both the attached and detached EQ. [Player tests](../../test_modern_silver.py)
- [x] Sharpen menu headings, CONFIG, VIDEO/VIS, the bitrate and sample rate badges and the dot-matrix title at fractional zoom. Preserve the controls’ hit areas. [Menu tests](../../test_modern_menus.py)

## 0.5.0 · Interface clarity, metadata and audio tools

- [x] Share vector playback icons between the standard player, Modern Silver, WindowShade and the three supported Classic smoothing styles. Keep the original bitmap buttons with smoothing disabled. Inset the icon, rim and highlight so each button stays readable during hover and press. [Control tests](../../test_modern_controls.py)
- [x] Match the controls across Modern Silver windows, the EQ, playlist and video and visualization drawers. Fit translated captions and keep row titles clear of durations. [Visual checks](modern-silver.md#other-checks)
- [x] Draw the elapsed and remaining clock at screen resolution. Check fractional skin zoom in combination with desktop scaling.
- [x] Match the volume grip in the main and compact players, give the LCD toggles hover and press feedback and keep CONFIG above the frame. Let users drag off [Reattach Visualizer](../../test_detached_controls.py) to cancel. Keep the Library sidebar legible with wider fallback fonts.
- [x] Build local [Arch and CachyOS packages](../../packaging/arch/README.md) and support openSUSE Tumbleweed with Zypper. [Distribution checks](../../test_distribution_install.py) · [Updater](../../test_update.py)
- [x] Give the Modern Silver seek handle and elapsed line a contrasting amber finish. Keep the same drag range in the main window and compact bars. Hide the handle for streams without a known duration. [Seek tests](../../test_modern_controls.py)
- [x] **TAG-07–08, ART-03** Preview [batch tag edits and cover changes](tags.md#050). Preserve unchecked tags, report each file’s result and offer a fresh review of failed files. [Dialog](../../test_tag_dialog.py) · [Transactions](../../test_batch_tags.py) · [Artwork](../../test_tag_artwork.py)
- [x] **CONV-05–08** Convert a selection with saved encoder settings, filename rules and metadata retention. Default to `~/Music` and avoid overwriting existing files. [Conversion checks](../../test_batch_conversion.py) · [Menu and preview tests](../../test_audio_tools.py)
- [x] **GAIN-07–09** Analyze ReplayGain by track or album and review the results before writing. [Analysis and tag checks](../../test_gain_scan.py) · [Review dialog](../../test_gain_dialog.py)
- [x] **OUT-02** Choose an audio output and recover when a device disconnects. [Output tests](../../test_audio_output.py) · [Private PipeWire checks](../../test-pipewire.sh)

See the [tag and conversion checks](tags.md) and [audio checks](sound.md).

## 0.5.1 · Docking and equalizer controls

- [x] Center a panel dropped above or below a target when the horizontal distance between centers is at most 10% of the target width. Keep Ctrl available for manual placement and preserve independent zoom. [Docking tests](../../test_docking.py)
- [x] Draw Modern Silver EQ sliders with amber position marks and larger, separated frequency labels. Give ON, AUTO and PRESETS the same button style as the player. Show balance as a percentage and crossfade in seconds. [Control rendering](../../test_modern_controls.py) · [Drawer checks](../../test_modern_eq.py)
- [x] Show live gain on hover and drag. Adjust a single band or the preamp with the wheel in 0.5 dB steps, or 0.1 dB with Shift, in Classic and Modern Silver. [Input tests](../../test_eq_input.py)
- [x] Show the active preset above PRESETS, preserve the selected name across restarts and refresh the browser when the editor changes saved presets. [Preset tests](../../test_equalizer.py) · [Browser tests](../../test_modern_tools.py)

## 0.5.2 · Saved requests and playlist imports

- [x] Start new profiles in [Modern Silver](../../README.md#modern-silver) with **Good Ol' Winamp** colors and automatic zoom. Preserve the saved skin, colors and zoom on upgrade. Keep the [regular interface](../../README.md#windows) available through **Ctrl+Alt+W**.
- [x] Keep the original Modern Silver EQ layout with sharper controls, live readings, wheel adjustments and the active preset. [Drawer checks](../../test_modern_eq.py)
- [x] Match the seek and volume controls to all 66 Modern Silver color presets and custom accents in the full and compact player. [Color checks](../../test_modern_controls.py) · [Live theme changes](../../test_modern_silver.py)
- [x] REQ-07 · Save named copies of pending requests. Restore matching occurrences on demand or optionally at startup without starting playback. [State and playback tests](../../test_request_lists.py)
- [x] REQ-08 · Send selected tracks or visible Smart View results to the front or end of the pending list, or play them now. Keep the source view and selection. [Library tests](../../test_saved_requests.py)
- [x] REQ-09 · Access the same manager from Jump to track, the queue and Library. Mark a saved copy as a favorite without tying it to future edits. [Manager tests](../../test_saved_requests.py)
- [x] REQ-10 · Check pending local files in the background while the dialog is open. Locate a missing track and update its saved references. [File checks](../../test_request_files.py)
- [x] LIST-05 · Preview a folder of playlists, including subfolders. Show skipped files, support cancellation and import only checked lists. [Import tests](../../test_playlist_folder.py)

## 0.6.0 · LinxAmp and full-screen visualizations

- [x] Rename LinuxWinamp to LinxAmp. Keep the previous launcher command and file associations usable. Migrate settings and skins without replacing an existing LinxAmp profile. [Update guide](../../README.md#update-linxamp) · [Profile locations](../../README.md#settings-and-backups)
- [x] Add **Pulse Ring**, **Afterglow**, **Silk**, **Waterfall**, **Warp Drive** and **Neon Peaks** to Modern Silver. Follow the audio, hold the picture on pause and settle on mute. [Live styles](visuals.md#live-styles)
- [x] Open a full-screen visualizer on GNOME with **F11**. Keep the detached window available after **Esc**. Dock it explicitly with **Reattach Visualizer**. [Window and playback checks](../../test_modern_vis.py)
- [x] Render at the display’s physical resolution, including 4K UHD, ultrawide and 8K. Preserve the aspect ratio and scale soft trails separately from the native waveform. [MilkDrop](../../test_milk_quality.py) · [AVS](../../test_modern_avs.py)
- [x] Document [KDE Plasma tray controls](../../README.md#tray-clicks) on X11 and Wayland, including KWin’s handling of restored windows.

## 0.7.0 · Playback and desktop tools

The six milestones proposed after 0.6.0 are now in one release. The [inventory](README.md) retains the original 0.2.0 comparison. Each guide describes the supported formats, defaults and limits.

- [x] **Side docking** · Align the top edges on either side at offsets up to and including 10% of the target height. Preserve **Keep size when docking**, independent zoom, Ctrl and Shift overrides. [Windows](window-preview.md#menus-and-gestures) · [Docking checks](../../test_docking.py)
- [x] **Desktop refinements** · Register the GNOME desktop name before Qt starts, share control feedback across menus and dialogs, and refit the layout after a monitor change. Review CPU and memory use and verify [pacman installation](../../packaging/arch/README.md) in a CachyOS VM.
- [x] **Album playback** · MIX-03, OUT-05, OUT-08. Support opt-in gapless playback for consecutive local WAV and FLAC tracks at a matching sample rate with crossfade off. Add mono output and a choice of output buffers. [Guide and sample checks](sound.md#070-playback-controls)
- [x] **Library and titles** · LIB-09, LIB-13–14, SMART-07, ATF-01–02, ATF-06, HIST-10. Browse covers, remember per-view searches, use technical filters, preview title templates and expire history while keeping ratings and play counts. [Library guide](library.md#070-album-browser)
- [x] **Keyboard and desktop controls** · KEY-05–08, SHELL-06, SHELL-08. Cycle focus, expose control names and enable custom shortcuts or media keys. Add optional file actions for Nautilus, Dolphin and Thunar. [Desktop guide](desktop.md#070-desktop-controls)
- [x] **Podcasts** · POD-01–08, HIST-12. Subscribe to RSS or Atom feeds, refresh, resume unfinished episodes and manage optional downloads. [Podcast guide](online.md#subscribe-and-listen-in-linxamp)
- [x] **Video** · VIDEO-01–03, VIDEO-11, FULL-04, TRACK-03. Configure the window, control playback in full screen, load SRT or WebVTT subtitles and request idle inhibition while video plays. [Video guide](video.md#070-video-controls)
- [x] **Portable music** · DEVICE-01, SYNC-01–03. Preview playlist changes and conflicts, copy to mounted folders and retry after disconnection. Existing files are preserved. [Transfer guide and simulation limits](devices.md#safe-first-sync)
- [x] **Skins and visualizations** · Add a [Bento layout](modern-silver.md#bento-layout) and import [static Modern player faces](modern-silver.md#static-modern-skins). Extend the supported [MilkDrop and AVS subsets](visuals.md#modern-silver-in-070) with four preset examples. MAKI, Windows components and shaders remain unsupported.

### Hardware and historical scope

* **Hardware and services** · Test [CD extraction and device protocols](devices.md) on real hardware. Check provider access and terms before planning a [live station directory](online.md) (RADIO-06–08). Direct stream playback already works.
* **Historical reference** · The [Windows plugin host, Pro registration and legacy add-on installer](extensions.md) remain archive items. The comparison spans several [Winamp editions](README.md#which-winamp), including retired features.

## 0.7.1 · Startup updates and launcher icons

- [x] Ask before checking GitHub for stable releases. Let users change their choice in Settings and review each update in any of the 12 interface languages.
- [x] Update official Git installations to the approved tag after checking local edits, history and dependencies. Keep playback running. Link system package users to the release downloads.
- [x] Restore missing icons for managed Git launchers, including launches through command symlinks. Refresh Plasma and GTK icon caches.

## 1.0.0 candidate

The [source on main](candidate.md) includes DSP and A–B controls, local lyrics and cue points, appearance presets, video adjustments and the [Linux plugin API](plugins.md). Advanced library, network and device tools are available from the terminal. The stable downloads remain at 0.7.1.

Checks on commit `9b02d38` covered 945 unit tests, seven short playback scenarios, launcher recovery, MPRIS, tray actions, PipeWire and Debian packaging. Isolated desktop sessions covered KDE Plasma on X11 and Wayland, plus Xfce. Local DEB and pacman upgrades from 0.7.1 passed. The 24-hour run stopped early. Physical devices and authenticated external services still need separate checks.

## Proposed milestones

These are proposals. Version numbers and scope may change.

| Version | Work remaining |
| --- | --- |
| 1.0.1 | Verify publisher signatures during updates, configure a Flatpak remote, improve recovery, review all 12 translations and desktop integrations, and offer opt-in error reporting. |
| 1.1.0 | Add graphical controls for track identification, cover lookup, duplicates, organization, BPM, key detection, Auto DJ, listening history services and plugins. |
| 1.2.0 | Integrate station browsing, recording schedules, live rewind, Jellyfin, Navidrome, Subsonic, Chromecast and DLNA into the player. Simplify phone pairing. |
| 1.3.0 | Add direct output controls, live DSP changes, LUFS normalization, output calibration and per-device presets. Improve gapless playback. |
| 1.4.0 | Add device discovery and graphical workflows for two-way sync, batch conversion, CD identification, ripping and burning. |
| 1.5.0 | Extend skin previews, theme editing, MilkDrop and AVS support, styled ASS/SSA subtitles and toolbar customization. |

Distribution work includes choosing a license for the application, automating builds, preparing RPM packages and reviewing publication to GitHub Releases, AUR and Flathub.

## AppImage and Flatpak

The goal is to run LinxAmp without cloning the repository or installing Python by hand. Keep the existing Debian, pacman and Git installation paths available.

### AppImage

- [x] Build a portable AppImage with the Python, Qt, GStreamer and FFmpeg components needed for playback. Include the bundled skins, icons and license notices.
- [ ] Test launch from a clean desktop without a development environment. Check paths with spaces, optional menu integration and replacing an older AppImage while preserving the user profile.
- [ ] Publish the verified image and SHA-256 checksum with download, launch and update instructions.

### Flatpak

- [x] Export the application with its desktop entry, icon and AppStream metadata. Install from a local repository and confirm playback through MPRIS.
- [ ] Prepare a reproducible Flatpak builder manifest for distribution.
- [ ] Check access to music, playlists, podcast downloads and removable drives. Use file pickers for additional folders and test what happens when access is denied.
- [ ] Verify tray controls, shortcuts, updates and the documented profile migration in the sandbox.
- [ ] Publish a verified installation source and document the install, update and removal commands.

### Checks for both formats

- [ ] Test on Ubuntu, Fedora, Arch or CachyOS, openSUSE Tumbleweed and an immutable desktop. Record the distributions and versions that pass.
- [ ] Verify local audio, video, internet radio and playlist import on X11 and Wayland. Confirm that file associations change only after explicit user approval.
- [x] Document [local builds, installation and test limitations](../../packaging/portable/README.md) in English and Romanian.

## Before each release

- [ ] Exercise the changed actions with the keyboard and mouse in both interfaces. Use duplicate entries and a large playlist. Verify Shift+↑/↓ extends and contracts the selection without moving playback.
- [ ] Run the [short verification suite](../../README.md#verify), including local seeking, live streams and PipeWire. Check Xfce tray behavior and GNOME window restoration separately.
- [ ] Test upgrade and restart with a disposable copy of a profile. Compare playlists, ratings, EQ curves, layout and scale.
- [ ] Publish the tagged build and checksum. Verify the download before upgrading the local installation.
