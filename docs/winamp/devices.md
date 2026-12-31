# Audio CDs, ripping, burning and portable players

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

Use a disposable image or a temporary mounted folder first. A successful simulation is evidence about the workflow only. Optical drives, removable devices and phone transports need separate compatibility results before they can be advertised.

Check the Linux side in [`media.py`](../../media.py), [`playlists.py`](../../playlists.py), [`conversion.py`](../../conversion.py), [`player.py`](../../player.py), [`install_deps.py`](../../install_deps.py).

## Disc playback and metadata

The guide explicitly notes that older CDDB integration was missing in 5.8 and 5.9.0. Establish provider availability independently for any future implementation. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| CD-01 | Detect optical drives and inserted audio discs | There is no optical drive model. | Missing | Study | Simulate two drives, an empty tray, a data disc and an audio CD. Keep the current selection on device removal. |
| CD-02 | List, group and eject drives from the library | Drives are not library nodes. | Missing | Later | Show track count and durations. Prevent eject during a write and allow cancellation during a read. |
| CD-03 | Play or enqueue a disc or selected tracks | No CD input is implemented. | Missing | Study | Play first and last tracks, seek and advance on a disc image. Retest on a real drive including eject during playback. |
| CD-04 | Launch the default player on disc insertion | The desktop entry advertises files only. | Missing | Study | Support explicit desktop media-handler selection. Leave unrelated user defaults alone. |
| CD-05 | Use Windows drive letters or cda:// locations | Linux paths and HTTP(S) URLs do not resolve Windows CD shortcuts. | Missing | Archive | Explain the source disc requirement and map a chosen local drive explicitly if migration is needed. |
| CD-06 | Read disc metadata including CD-Text where available | No disc table of contents or text reader. | Missing | Study | Compare a disc with and without embedded titles and provide editable track-number fallbacks. |
| CD-07 | Look up album data using the old CDDB integration | The historical lookup is absent. | Missing | Archive | If a replacement service is approved, preview candidate matches and keep manual editing available offline. |

## CD extraction and file output

The old [Pro FAQ](https://winampheritage.com/faq) distinguishes speed and MP3 encoding entitlements. Avoid carrying old licensing assumptions into the Linux design. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| RIP-01 | Extract the selection or the full disc | File conversion exists without a disc reader. | Missing | Study | Select nonconsecutive tracks, then all tracks. Verify start and end sectors, duration and order. |
| RIP-02 | Select a read engine and maximum extraction speed | No drive or speed preferences. | Missing | Study | Query supported options, report effective speed and avoid applying unsupported drive controls. |
| RIP-03 | Choose MP3, AAC/M4A, FLAC, WAV, Ogg Vorbis or WMA as offered by the edition | Several encoders exist for local conversion only. | Missing | Study | Probe local encoders, generate an authorized test track per available output and decode it independently. |
| RIP-04 | Set bitrate, channel mode and quality | The file converter uses defaults. | Missing | Later | Reuse [encoding profiles](tags.md) and validate options before starting a rip. |
| RIP-05 | Choose the target folder and filename pattern | No extraction naming rules. | Missing | Later | Preview track, album, artist, path separators and extension case. Prevent accidental overwrites. |
| RIP-06 | Write album and track metadata | Individual file edits exist after conversion. | Missing | Later | Check artist, compilation handling, track offset, track/total, comment and a disc with no metadata. |
| RIP-07 | Add successful tracks to the library | An extracted-track import path is absent. | Missing | Later | Index each finished output once and omit failures without altering playback. |
| RIP-08 | Calculate ReplayGain after extraction | Playback reads tags. No analyzer exists. | Missing | Later | Use the [album analyzer](sound.md) only after all selected outputs succeed or an incomplete group is acknowledged. |
| RIP-09 | Generate an M3U or PLS for a ripped album | Playlist export already exists separately. | Missing | Later | Write a relative-path playlist in disc order with a user-selected name. Never include a failed extraction. |
| RIP-10 | Report progress, errors and read speed | Only conversion progress exists. | Missing | Study | Show per-track and overall progress. Cancel, handle a read error and verify partially written files are isolated. |

## Historical audio CD writing

The 5.6 comparison lists audio CD burning. The 5.9 column omits it. The original feature covered audio discs, with no general ISO authoring claim. See [Winamp FAQ](https://winampheritage.com/faq) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| BURN-01 | Build an ordered audio CD compilation | No burn queue exists. | Missing | Archive | For a feasibility test, calculate length and capacity before inserting media. Mark incompatible sources. |
| BURN-02 | Choose a recorder and supported write speed | There is no burner backend. | Missing | Archive | Exercise read-only device enumeration and a simulated speed selection. Document hardware limitations. |
| BURN-03 | Write and report completion of an audio CD | There is no physical write action. | Missing | Archive | Use simulation for tests. A real burn would need an explicitly chosen blank disc, recorder and final confirmation. |

## Portable device families and browsing

Original compatibility was model-specific. Folder access from the desktop does not establish support for a device’s database or synchronization protocol. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Media Library](https://www.meggamusic.co.uk/winamp/docs/help/The_Media_Library.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| DEVICE-01 | Use a USB mass-storage player or thumb drive | Mounted files can play and relative playlists can be exported. There is no device profile. | Partial | Later | Recognize an explicitly selected removable folder, report space and test a read-only mount. |
| DEVICE-02 | Support MTP and PlaysForSure players | There is no MTP connection layer. | Missing | Study | Use a virtual device first and test an actual model for listing, transfer, reconnection and partial writes. |
| DEVICE-03 | Connect an Android device by USB or Wi-Fi | No paired wireless or Android protocol is present. | Missing | Study | Separate mounted storage, MTP and authenticated wireless transport. Verify pairing, denial and disconnect per mode. |
| DEVICE-04 | Manage supported classic iPods | No iPod database adapter. | Missing | Study | Use a test database for Classic, Mini, Shuffle or Nano generations 1–4. Never infer support for iPhone, Touch or later Nano models. |
| DEVICE-05 | Support Creative Nomad, Zen and related players through the historical interface | No vendor-specific backend. | Missing | Archive | Identify exact models and transport first. Prefer ordinary mounted or MTP access when available. |
| DEVICE-06 | Synchronize Windows Mobile through ActiveSync | No Windows ActiveSync stack. | Missing | Archive | Retain as a historical capability unless a concrete supported device is available. |
| DEVICE-07 | Browse a device with two or three filters and separate videos | No device browser. | Missing | Later | Reuse the library browser with only fields the device supports. Keep video items separate on request. |
| DEVICE-08 | Play and enqueue device selections directly | Possible for readable mounted files only. | Partial | Later | Play selected files without a copy. Handle an unplug with a useful message and keep local references. |
| DEVICE-09 | Edit device tracks, ratings and covers | Ordinary mounted files can use the regular tag editor. No device metadata sync. | Missing | Later | Show per-device capabilities and preview changes. Verify unsupported artwork or ratings are left intact. |
| DEVICE-10 | Create and edit playlists on a portable player | Generic file export exists without playlist management on the device. | Missing | Later | Write relative or device-specific paths, reconnect and verify order and duplicate entries. |
| DEVICE-11 | Copy selected tracks back to Local Media | No managed copy-back function. | Missing | Later | Choose a destination and naming convention, handle conflicts and import only verified files. |
| DEVICE-12 | Delete selected items from a device | There is no destructive device action. | Missing | Study | Preview exact paths on the chosen device. Confirm locally and keep the original PC files. |

## Transfer, sync and AutoFill

### Copy to a mounted folder in LinxAmp

1. Mount the player or drive. Choose **Play → Portable device** in Modern Silver or **Portable device** in the main menu of the regular and Classic layouts. Use **Add folder…** to select a folder on that volume. For individual files, select tracks in the playlist and use **Send to → Portable device**.
2. Choose **Checked playlists** or **All except checked playlists**. Tick the lists to include or exclude. **Include current queue** adds the local tracks in the live queue. LinxAmp remembers the playlist selection separately for each folder.
3. Choose **Preview**. Check free space, pending bytes, filenames and conflicts. The preview compares existing files by content and identifies case-insensitive name collisions. Streams and missing sources are skipped. A playlist with an unavailable track is marked incomplete.
4. Choose **Copy** to write the ready files into the selected folder. Saved playlists become relative UTF-8 M3U8 files with the original order and repeated entries. A track used by multiple lists is copied once. Existing files are never replaced. If a changed playlist conflicts with an existing file, choose a fresh destination or rename the old file yourself.
5. Switch folders to check each transfer queue. **Cancel** stops that folder’s transfer. If a drive disappears, reconnect the original, choose **Retry preview**, inspect the additions and choose **Copy** again. Completed files remain on the device. A repeat preview of unchanged content has no additions.

**Keep on device** identifies previously copied files outside the current selection. LinxAmp never deletes them. **Forget** removes the saved folder choice and sync settings only. If the device remounts with a different filesystem identity, confirm the destination yourself, forget the old selection and add it again.

The [folder tests](../../test_portable.py) simulate disconnection, replacement, cancellation, read-only storage and insufficient space. They do not establish compatibility with a specific USB player, MTP implementation or device database. The comparison below retains the 0.2.0 baseline.

See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| SYNC-01 | Send selected media manually | There is no device destination under Send To. | Missing | Later | Queue two files and a playlist. Verify the destination identity again before writing. |
| SYNC-02 | Show a separate transfer queue per device | There is no portable transfer manager. | Missing | Later | Display pending bytes, progress, failure, cancellation and retry for two simulated drives. |
| SYNC-03 | Sync selected playlists or everything except exclusions | No sync policy is saved. | Missing | Later | Preview additions, existing files and proposed removals. A second run without changes should do no work. |
| SYNC-04 | Sync the entire library or a query result | No device query engine. | Missing | Later | Evaluate a saved rule against a consistent library snapshot and check available capacity. |
| SYNC-05 | Sync only recent podcast episodes | Depends on [subscriptions](online.md). | Missing | Later | Choose channels and an episode count. Deduplicate episodes also present in playlists. |
| SYNC-06 | Automatically sync or fill on connection with a minimum interval | No action is triggered on device insertion. | Missing | Study | Require explicit per-device opt-in, stable identity and elapsed time. Never modify a new device automatically. |
| SYNC-07 | Fill to a target percentage with optional rating bias | No AutoFill planner. | Missing | Later | Respect free-space reserve, prefer highly rated items when selected and terminate on an empty candidate set. |
| SYNC-08 | Restrict AutoFill by query or complete album | No album-aware selection. | Missing | Later | Fit a whole album or skip it when room runs out. Record why a candidate was excluded. |
| SYNC-09 | Transcode incompatible media or material above a bitrate threshold | Only manual single-file conversion is available. | Missing | Later | Choose the preferred supported encoder, preserve compatible originals and count the encoded output size. |
| SYNC-10 | Specify device paths, supported formats and playlist folder | No per-device settings exist. | Missing | Later | Test a custom folder tree, names differing only in case and a device with a small format allowlist. |
| SYNC-11 | Clean empty folders, refresh the cache and rescan | No on-device database or cleanup workflow. | Missing | Study | Limit cleanup to explicitly managed, empty directories. Rebuild cache after unplug and detect external changes. |

### Safe first sync

Prepare a temporary source and two empty destinations with different identities. Plan a one-way copy to one destination, unplug it before the first write and substitute the other at the same path. The operation must stop. Reattach the original, copy, verify contents and repeat. The second run must report zero new files. Test a read-only destination, a collision and low space before enabling any automatic transfer.
