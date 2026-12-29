# Winamp feature inventory and implementation plan

**529 checks in 15 areas**, comparing the Windows desktop player with [LinuxWinamp 0.2.0](https://github.com/gabriel-moisa/LinuxWinamp/releases/tag/v0.2.0). Each check has a stable ID, the behavior to compare, the Linux baseline, an implementation priority and a way to verify the result.

**Start with** [the 0.3.0~dev2 window preview](window-preview.md), [the 0.3.0 Media Library preview](#030-media-library-preview), [the implementation sequence](#what-to-build-first), [progress after 0.2.0](#progress-after-020), [the keyboard map](shortcuts.md) or [the story of Mike the llama](extensions.md#first-run-demo-mascot-and-easter-egg).

**Next version** · The [0.3.0~dev2 preview](https://github.com/gabriel-moisa/LinuxWinamp/blob/winamp-windows/docs/winamp/window-preview.md) includes all 27 first-priority checks, two additional Smart View features and nine Classic window options. Its guide explains how to run it alongside the regular player with a separate profile and tray icon. The [library checklist](https://github.com/gabriel-moisa/LinuxWinamp/blob/winamp-windows/docs/winamp/README.md#030-media-library-preview) covers ratings, play counts, filters, Smart Views and watched folders. The tables and offline exports here keep the 0.2.0 baseline.

## Inventory

| Area | Checks | Available | Linux | Partial | Missing | Unverified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Player, transport and play order](transport.md) | 35 | 27 | 0 | 4 | 4 | 0 |
| [Playlist Editor and Jump to File](queue.md) | 46 | 19 | 0 | 7 | 20 | 0 |
| [Saved playlists, imports and file exchange](playlists.md) | 29 | 16 | 3 | 6 | 3 | 1 |
| [Ratings, history and bookmarks](history.md) | 21 | 1 | 2 | 2 | 16 | 0 |
| [Local Media, Smart Views and watched folders](library.md) | 42 | 5 | 2 | 10 | 25 | 0 |
| [File information, titles, covers and conversion](tags.md) | 34 | 8 | 1 | 7 | 18 | 0 |
| [Equalizer, ReplayGain, output and transitions](sound.md) | 35 | 14 | 1 | 5 | 15 | 0 |
| [Formats, decoders and discovery](formats.md) | 33 | 16 | 0 | 6 | 5 | 6 |
| [Video window, fullscreen and tracks](video.md) | 22 | 5 | 2 | 6 | 9 | 0 |
| [Classic windows, skins, Modern and Bento](windows.md) | 46 | 11 | 2 | 18 | 15 | 0 |
| [Analyzer, oscilloscope, AVS and MilkDrop](visuals.md) | 30 | 2 | 0 | 6 | 22 | 0 |
| [Internet radio, services, podcasts and downloads](online.md) | 42 | 3 | 3 | 2 | 34 | 0 |
| [Audio CDs, ripping, burning and portable players](devices.md) | 43 | 0 | 0 | 2 | 41 | 0 |
| [Desktop integration, hotkeys and preferences](desktop.md) | 37 | 4 | 10 | 8 | 15 | 0 |
| [Components, plugins, installation and the llama](extensions.md) | 34 | 0 | 10 | 6 | 18 | 0 |
| **Total** | 529 | 131 | 36 | 95 | 260 | 7 |

**Available** means the core action exists. **Linux** marks an equivalent through a Linux workflow, such as MPRIS. **Partial** means part of the workflow exists. **Missing** means there is no corresponding command or integration in the baseline. **Unverified** marks an open compatibility question, usually a missing test fixture.

These are checks of varying size. A single shortcut and an entire device adapter have different costs. Some rows are alternative workflows, optional plugins, historical services or Linux-specific acceptance checks. The totals cannot be interpreted as a percentage of Winamp reproduced, a count of bugs or a list of tests already passed.

## What to build first

The **First** group contains 27 checks. The table keeps the original implementation order and acceptance criteria. Each step should leave a usable player and preserve existing profiles.

| Step | Work and identifiers | Ready when |
| --- | --- | --- |
| 1 | [Discover playable files](formats.md) · AUDIO-08, AUDIO-10, CONTAINER-05 | Direct open, file picker and folder scan agree for W64, VOC, SND, ASF and M2V. Verify audio and video independently on both supported Ubuntu versions. |
| 2 | [Stars](history.md) · RATE-01–03 | One through five stars or unrated persist across views, restart and path repair. Favorites remain separate. No file is retagged without an explicit request. |
| 3 | [Listening statistics](history.md) · HIST-02–08 | Counts, dates, opt-outs and time thresholds pass tests for seek, pause, failure, replay, crossfade and reconnect. |
| 4 | [Library browser](library.md) · LIB-02, LIB-07–08 | A library-only import leaves playback alone. Choose Audio or Video and refine by genre, artist and album. |
| 5 | [Smart Views](library.md#dynamic-views-and-query-editor) · SMART-01–06 | Save and edit rules. Run [Liked but overlooked](library.md#first-end-to-end-example) and compare it with a static playlist. |
| 6 | [Watched folders](library.md#watch-folders-and-scanner-policy) · WATCH-01–05 | Add, edit, remove and rescan roots manually, on startup or by interval. An inaccessible or unplugged drive cannot erase the library. |

### After that

* **Playlist editing.** Add a preview for missing items and duplicates, path sorting and per-entry overrides. Keep the existing **Play next** action distinct from a [separate request queue](queue.md#proposed-queue-model).
* **Metadata and audio.** Add [batch tags, artwork and conversion profiles](tags.md), then [loudness analysis and output selection](sound.md). Share the safety and progress UI between long-running jobs.
* **Controls and presentation.** Address [shortcut conflicts](shortcuts.md), user-configurable media bindings, output diagnostics, fullscreen visualization and the missing video preferences.
* **Online media.** Start with [manual RSS subscriptions](online.md#podcasts-and-downloads) and an explicit, cancelable download list. Assess external directories separately.
* **Larger integrations.** Test a non-destructive [USB folder sync](devices.md#safe-first-sync) before model-specific protocols. Evaluate CD extraction, Modern skins, AVS and MilkDrop independently with small fixtures and stated compatibility limits.

| Plan | Checks | Meaning |
| --- | ---: | --- |
| Keep | 167 | Protect an existing workflow in regression tests. |
| First | 27 | Implement in the order above. |
| Next | 104 | Useful follow-up once its dependencies exist. |
| Later | 126 | Smaller options, refinements and less common workflows. |
| Study | 73 | First establish technical feasibility, supported platforms or an authorized provider. |
| Archive | 32 | Retain historical context. No implementation commitment. |

## Progress after 0.2.0

The counts above describe the released package. The checkout includes [the first compatibility fixes](https://github.com/gabriel-moisa/LinuxWinamp/commit/1e62bc958b33b0bab0f469e5f4ff11e5e5c719ba) and later changes listed below. Use the [test instructions](../../README.md#verify) to reproduce the automated checks.

| Checks | What changed and how it was checked |
| --- | --- |
| [AUDIO-04](formats.md) and [Left / Right](shortcuts.md) | Local FLAC playback now supplies the first audio frame as the seek point for time zero. A Classic keyboard test uses a generated file with a seek table and binary metadata. Seek forward and back near the start, repeat while paused and resume on the same queue item. |
| [AUDIO-08, AUDIO-10 and CONTAINER-05](formats.md) | The file picker and folder import recognize SND, VOC, W64, ASF and M2V. Generated files played on Ubuntu 24.04 and 26.04, including audio-only ASF, ASF with video and silent M2V. A raw M2V stream may lack duration and seeking. |
| [EDIT-03](queue.md) | [Shift+↑ and Shift+↓](https://github.com/gabriel-moisa/LinuxWinamp/commit/e2e728e77a1369ca52c56fca7ab8b36ab258247e) extend a Classic playlist selection and shrink it when the direction reverses. The [range tests](../../test_selection.py) cover scrolling, duplicate entries, filtering and the playing row. |
| [WIN-02 and WIN-11](windows.md) | [EQ and Thinger sizing](https://github.com/gabriel-moisa/LinuxWinamp/commit/b0328e77eb16809f4f50f427e6dd9e27df4cd735) keeps a fixed panel from inheriting a tall list’s height. The [docking tests](../../test_docking.py) check all four edges, manual sizes and recovery of older layouts. A default EQ at 125% stays 344 × 145 logical pixels beside a 455 × 550 playlist when the screen allows. |
| [CLASSIC-10](windows.md) | The small scale button now identifies its action. A test clicks it at 100% and checks for 200%. The [window guide](window-preview.md) explains how to set its visibility. |
| [JUMP-01 and JUMP-02](queue.md) | Restoring a Classic dialog keeps the cursor and selection direction. Type **mid**, hide, restore and type **night**. Both layouts must show **midnight**. |
| [TRAY-01 through TRAY-03](desktop.md) | Xfce tests exercise all three buttons, menu actions, typing, a quick restart and sustained host loss. The player also recovers from loss of an XEmbed-only host on X11. The native Wayland checks used labwc with the Xfce 4.20 panel, including open Settings and detached Classic panels. |
| [RADIO-11 and RADIO-12](online.md) | Loopback tests now press Stop while a dropped ICY connection or live HLS outage is waiting to retry. The server sees no further request. Buffer preferences remain open. |

## 0.3.0 window preview

The [window guide](window-preview.md) covers the new layout, scale and control preferences on `winamp-windows` (**0.3.0~dev2**). This branch includes the library features listed below. The [EQ sizing fix](https://github.com/gabriel-moisa/LinuxWinamp/commit/b0328e77eb16809f4f50f427e6dd9e27df4cd735) and [Shift selection](https://github.com/gabriel-moisa/LinuxWinamp/commit/e2e728e) are also on `main`.

## 0.3.0 Media Library preview

The [winamp-library branch](https://github.com/gabriel-moisa/LinuxWinamp/tree/winamp-library) identifies itself as **0.3.0~dev1**. The official download is still [0.2.0](https://github.com/gabriel-moisa/LinuxWinamp/releases/tag/v0.2.0). The feature tables and offline exports keep the 0.2.0 baseline so comparisons remain reproducible.

This preview implements all 27 checks in the **First** group, plus SMART-08 and SMART-09. It also includes the local FLAC seek fix. The regular and Classic layouts share the same library and playback engine.

| Scope | How to try it | Regression coverage |
| --- | --- | --- |
| AUDIO-08, AUDIO-10 and CONTAINER-05 | Add a folder containing SND, VOC, W64, ASF or M2V. An audio-only ASF file should play without opening a video window. | [Discovery, audio, video and arrow-key seeking](../../test_linuxwinamp.py) |
| RATE-01–03 | Select tracks and use **Shift+F10 → Rating**. Show and sort the [Rating column](../../README.md#columns). Duplicate paths share stars. Favorites and tags stay separate. | [Menus, duplicate rows, sorting, restart and path repair](../../test_library.py) |
| HIST-02–08 | Show **Play count** and **Last played**. Adjust [history settings](../../README.md#listening-history) for local files and streams. A seek skips audio without adding listening time. | [Clock thresholds, privacy, crossfades, reconnects and dates](../../test_library.py) |
| LIB-02 and LIB-07–08 | Choose **Add → Add to library**, then filter **Library** by type, genre, artist and album. The queue stays put. | [Paused imports, linked filters, cover art and media detection](../../test_library.py) |
| SMART-01–06 and SMART-08–09 | Try [Liked but overlooked](../../README.md#smart-views), save a copy and change a rating. The live results update. A playlist saved earlier keeps its entries. | [Rules, ordering, dates, keyboard editing and snapshots](../../test_smart.py) |
| WATCH-01–05 | Add a local folder under [Watched folders](../../README.md#watched-folders). Scan once, then optionally enable startup or interval scans. Removal from the library requires a review and a fresh scan. | [Offline drives, nested roots, cancellation, reappearing files and restart](../../test_watched.py) |

### Try the earlier library preview with a separate profile

With the [runtime dependencies](../../README.md#install-from-a-checkout-on-linux) available, run these commands from a directory where you want a separate checkout.

```bash
git clone --branch winamp-library --single-branch https://github.com/gabriel-moisa/LinuxWinamp.git LinuxWinamp-preview
cd LinuxWinamp-preview
dbus-run-session -- env XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}/linuxwinamp-preview" ./linuxwinamp.py
```

This leaves the desktop launcher and stable profile in place. Keep the two profiles separate. A 0.2.0 writer can drop fields introduced in the preview. The [upgrade test](../../packaging/check-upgrade.py) creates its own profile, upgrades it from 0.2.0, checks the previous settings and collections, then reopens it with new ratings and a Smart View.

### Release checks

The [tested dev1 player revision](https://github.com/gabriel-moisa/LinuxWinamp/commit/7ee3b08c287cd0f13d4c5331589572a88cb6c73e) passed 322 automated tests on both Ubuntu 24.04 and 26.04. Testing included isolated package upgrades with 5,000 named stations, a duplicate queue item, non-ASCII paths and saved settings. The [Xfce desktop test](../../test-xfce.sh) covers panel restarts, saving a Smart View after hiding it to the tray and reviewing a missing file during playback.

Before publishing a stable 0.3.0, review the extended playback and folder-scan results. Run the [verification suite](../../README.md#verify) on the final versioned source, verify both fresh installation and upgrade, and check the package checksum. The current preview has no stable tag.

The next separate work includes a review for duplicate and missing playlist entries, richer metadata for Smart Views (SMART-07), batch tag editing and output selection. The remaining items in the original comparison have their own priorities.

## Which Winamp

| Reference | What the comparison includes |
| --- | --- |
| [Winamp 2 Classic](https://winampskins.neocities.org/) and [Winamp 5 controls](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/) | Separate player, EQ and editor windows, bitmap skins, Windowshade, compact controls and context-sensitive keyboard behavior. |
| [Winamp 5.6 family](https://support.winamp.com/winamp-desktop-player-for-windows) | The principal inventory of controls, library, settings, bundled plugin families, file extensions, installer options, devices and services. The same guide mixes eras. Use its version comparison for differences. |
| [Older Free and Pro editions](https://winampheritage.com/faq) | Historical restrictions included extraction and burning speed, plus MP3 encoding. Older editions could burn audio CDs. Do not infer a general data-disc writer. |
| [Winamp 5.8 beta](https://www.neowin.net/software/winamp-58-build-3660-beta-official/) | Changed the former Pro model, audio and video components, CD backend and module playback. Its notes list removal of bundled JTFE, the old Now Playing plugin and Windows Media DRM. |
| [5.9 comparison](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.9.1–5.9.2 notes](https://www.techspot.com/downloads/3-winamp-full.html) | The guide omits CD burning, bulk auto-tagging, dynamic recommendations and the old integrated web search from the 5.9 column. The later notes document optional provider modules, Fanzone and Hotmix. The reference ends at 5.9.2 build 10042. |

The scope is the original **Windows desktop line**, including documented optional components and selected legacy workflows. It excludes the separate web and mobile applications, third-party add-ons beyond the documented interfaces, and unnamed rare file variants. A feature appearing in an old guide does not establish that its server still operates. Sources for each section are linked beside the checks. The acceptance criteria are proposed Linux tests, including edge cases beyond the Windows documentation.

## How to verify and maintain the list

1. Reproduce the baseline behavior with an isolated profile. Compare the linked code with the [tagged source](https://github.com/gabriel-moisa/LinuxWinamp/tree/v0.2.0) if main has changed. Distinguish reading code, testing a fixture and verifying actual hardware.
2. Reference the ID in the change or test. Keep IDs stable. For follow-up work record the tested commit, platform and result separately so that the 0.2.0 baseline stays meaningful.
3. Exercise normal and Classic views. Confirm focus, accessibility, persistence, duplicate paths, error recovery and cancellation. Test Xfce and GNOME, and distinguish X11, XWayland and native Wayland. See [desktop acceptance](desktop.md#linux-desktop-acceptance).
4. Run [the verification suite](../../README.md#verify) and the affected acceptance checks. Use private sinks for signal measurements and loopback stations for failure tests. Record any hardware, codec or provider that remains unverified.
5. Check the inventory with `python3 docs/winamp/catalog.py`. Add `--csv` to print the checks in spreadsheet format or `--html` for a searchable offline page. For example, from the project root run the following commands.

```sh
python3 docs/winamp/catalog.py --csv > winamp-inventory.csv
python3 docs/winamp/catalog.py --html > winamp-inventory.html
```
