# LinuxWinamp release checklist

[Winamp feature inventory](README.md) · [Window controls](window-preview.md) · [Keyboard shortcuts](shortcuts.md)

**[0.4.5](https://github.com/gabriel-moisa/LinuxWinamp/releases/tag/v0.4.5)** · [Audio associations and Modern Silver details](#045--audio-associations-and-modern-silver-details)

**0.4.3 adds [visualizations and album art](#043--visualizations-and-album-art).** Try the nine built-in presets from View → Visualizations.

**0.4.2 includes [Modern Silver](../../README.md#modern-silver).** Choose the built-in skin from Ctrl+Alt+W.

**0.4.1 adds [Classic windows and skin management](#041--windows-menus-and-skins).** See the [window guide](window-preview.md) and [coverage](README.md#041-classic-windows-and-skins).

**0.4.0 implements all 14 playlist and request checks.** See the [usage guide](../../README.md#playlist-editing-and-requests) and [tests](README.md#040-playlist-editing-and-requests). Plans after 0.4.5 are tentative. A checked box means the change is implemented in the project.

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

- [ ] **TAG-07–08, ART-03** Preview batch tag edits and cover changes before writing. Report individual failures and preserve originals on error.
- [ ] **CONV-05–08** Convert a selection with saved encoder settings, filename rules and metadata retention. Default to `~/Music` and avoid overwriting existing files.
- [ ] **GAIN-07–09** Analyze ReplayGain by track or album and review the results before writing.
- [ ] **OUT-02** Choose an audio output and recover when a device disconnects.

See the [tag and conversion checks](tags.md) and [audio checks](sound.md). Later candidates include saved requests and Library integration (REQ-07–10), podcasts and video controls. Loading external [Modern and Bento skins](windows.md) still needs a feasibility study. Classic `.wsz` support does not imply `.wal` support.

## Before each release

- [ ] Exercise the changed actions with the keyboard and mouse in both interfaces. Use duplicate entries and a large playlist. Verify Shift+↑/↓ extends and contracts the selection without moving playback.
- [ ] Run the [short verification suite](../../README.md#verify), including local seeking, live streams and PipeWire. Check Xfce tray behavior and GNOME window restoration separately.
- [ ] Test upgrade and restart with a disposable copy of a profile. Compare playlists, ratings, EQ curves, layout and scale.
- [ ] Publish the tagged build and checksum. Verify the download before upgrading the local installation.
