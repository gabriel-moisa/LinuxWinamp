# File information, titles, covers and conversion

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

Use disposable tagged files with known audio, multiple pictures, blank fields, accented names and a tag outside the editor’s field set. Save originals for comparison. File changes are always separate from cosmetic display choices.

Check the Linux side in [`tag_editor.py`](../../tag_editor.py), [`media.py`](../../media.py), [`columns.py`](../../columns.py), [`classic_panels.py`](../../classic_panels.py), [`conversion.py`](../../conversion.py), [`linuxwinamp.py`](../../linuxwinamp.py).

## 0.5.0 preview

Select an album and press **Alt+3**. Check **Genre** and enter a new value. The other fields stay untouched, even when they show *Mixed values*. A checked empty field removes that tag. **Review changes** shows old and new values per file. Select a row to read its path and complete changes. **Back** revises the proposal. **Save** commits the reviewed changes.

The front cover accepts a local JPEG or PNG of up to 16 MiB and 48 megapixels. **Reset** discards the proposed artwork edit. **Remove** removes the embedded front after you save. The editor leaves sidecar files and other picture types alone. MP4 and legacy Ogg cover lists have no picture types, so the first entry acts as the front. Removing it can reveal the next image. The player can also fall back to another picture or a nearby cover file.

The batch worker reads each distinct file once for the selection, including repeated playlist entries. It stages each write in the original directory, verifies the tags and pictures and checks the file for external changes before replacement. Read-only and hard-linked files are reported separately and streams are never fetched. Cancel finishes the current file and leaves later files alone. **Retry failed files** reads those files again and requires another review. The previous successes remain saved.

The comparison tables below keep the 0.2.0 baseline. See the [interactive checks](../../test_tag_dialog.py), [batch tests](../../test_batch_tags.py) and [artwork tests](../../test_tag_artwork.py).

### Convert a selection

Select local tracks, right-click and choose **Convert selection…**. Pick FLAC, WAV, MP3, AAC (M4A) or Opus. A preset saves the encoder settings and filename pattern. Each new dialog starts in `~/Music`. Click a field button to insert it at the cursor. For example, `{artist}/{album}/{track} - {title}` creates an artist folder and an album folder. Choose `{filename}` to reuse the original stem. LinuxWinamp supplies the extension.

**Preview** lists the proposed paths before any files are created. Try two sources with the same destination, a pre-existing file and a stream. The converter skips conflicts and streams. Select a row for details. **Back** lets you change the proposal. **Add to queue** appends only completed files. Cancel a long encode and check that earlier results remain and the partial output disappears.

Check text tags and the front cover after conversion. The results flag fields or artwork that could not be preserved, particularly with WAV. Conversion discards old loudness measurements. Use [Scan ReplayGain](sound.md#050-preview) on the new files. See the [conversion checks](../../test_batch_conversion.py) and [dialog tests](../../test_audio_tools.py).

## Read and edit tags

The editable Linux set is MP3, FLAC, M4A, M4B, Ogg Vorbis and Opus. A file can be playable even when the editor opens it read-only. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp release history](https://winampheritage.com/version-history).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| TAG-01 | Inspect audio properties | Alt+3 shows available details for a local file. | Available | Keep | Check format, length and bitrate for known and unknown metadata. Inspect a file other than the one playing. |
| TAG-02 | Edit artist, title, album and genre | Mutagen stages a copy, verifies changes and replaces the source on success. | Available | Keep | Round-trip non-Latin values, blank a field and verify the audio and untouched tags survive. |
| TAG-03 | Edit album artist, date, disc and track | All four fields are available on editable formats. | Available | Keep | Test a compilation and a multi-disc album with track totals. Report invalid values without changing the source. |
| TAG-04 | Read different metadata conventions | The reader handles common ID3, MP4, Vorbis, Windows Media and RIFF fields. | Partial | Next | Compare the same album across formats and verify fallback with incomplete tags and non-ASCII text. |
| TAG-05 | Expose more music fields | Composer, publisher, comments, tempo and other extended data lack first-class editing. | Missing | Next | Change a comment and composer, confirm search and verify unrelated frames survive. |
| TAG-06 | Inspect and control format-specific tags | The editor presents normalized fields only. | Missing | Later | Compare conflicting ID3 versions, show the selected source and preserve unsupported private fields. |
| TAG-07 | Edit metadata for a group | The current command opens one item. | Missing | Next | Select an album, set only genre and keep distinct titles. Distinguish mixed, unchanged and explicitly blank fields. |
| TAG-08 | Review and apply changes across multiple files | One write has conflict detection. Batch reporting is absent. | Missing | Next | Handle an externally modified file and a read-only item. Report exact successes and allow retry of failures only. |
| TAG-09 | Identify tracks and fill tags in bulk using a service | No automatic lookup. The 5.6 service feature is absent from the 5.9 comparison. | Missing | Archive | Document the historical workflow. Any replacement must preview differences and request permission before sending metadata. |
| TAG-10 | Choose when to read tags | LinuxWinamp automatically reads metadata in the background. | Partial | Later | Compare import-time, on-view and play-time scanning with a large folder and verify that the UI remains responsive. |
| TAG-11 | Choose the library or file as title authority | Metadata is cached and refreshed. There is no independent source preference. | Missing | Later | Change a file externally while an override exists. Show which text wins and preserve both values. |

## Advanced Title Formatting

A format defines presentation. It should be possible to preview it against an untagged file, a fully tagged track and a station before saving. See [Winamp ATF reference](https://www.meggamusic.co.uk/winamp/docs/help/atf/atf_help.htm) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| ATF-01 | Format titles using metadata fields | There is a built-in artist and title display plus selectable columns. There is no editable pattern. | Partial | Next | Support a user pattern with artist, track number, title and album. Revert to the built-in pattern with one action. |
| ATF-02 | Use optional sections, literals and fallbacks | No ATF parser. | Missing | Next | Suppress the artist separator when artist is missing. Show a filename when title is blank and render literal brackets safely. |
| ATF-03 | Use conditions and string functions | Only fixed field composition exists. | Missing | Next | Test fallback, case conversion, trimming, padding and nested conditions against a documented subset. |
| ATF-04 | Use arithmetic, logical tests and path functions | No expression evaluator. | Missing | Later | Check valid numeric comparisons, division by zero, basename extraction and a parent directory on both path styles. |
| ATF-05 | Use metadata supplied by the library or decoder | No variable list for display patterns. | Missing | Later | Enumerate available fields by source. An unavailable value should degrade to a documented empty value. |
| ATF-06 | Preview, reset and get syntax help | No template UI. | Missing | Next | Show valid examples and the position of malformed input. Leave the last valid pattern active on error. |
| ATF-07 | Show underscores or encoded spaces as ordinary spaces | File URL normalization exists. There are no independent display switches. | Partial | Later | Change the label only. Opening, sorting and exporting still use the real path. |
| ATF-08 | Scroll a long song title in the Classic player | The Classic ticker advances on long titles. | Available | Keep | Check wrap, pause, compact mode and rapid track switches with long Unicode text. |

## Album artwork

The Classic player and regular window have different available space. Verify the cover in the viewer, library and desktop integration independently. See [Winamp FAQ](https://winampheritage.com/faq) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| ART-01 | Use embedded cover art | The reader prefers a front picture where the container identifies one. | Available | Keep | Embed a back cover first and a front cover second. Verify the front appears. |
| ART-02 | Find external covers | Common cover, front, folder and same-stem JPEG or PNG files work. Album-title naming and other image types need review. | Partial | Next | Test lookup precedence, mixed-case filenames, album-title artwork, a corrupt image and the source-size limit. |
| ART-03 | Add, replace or remove artwork in File Info | The player reads images only. | Missing | Next | Preview a replacement on a copy, cancel, then save and reopen. Preserve additional pictures and all music tags. |
| ART-04 | View artwork by album | Only the playing track has integrated preview. | Missing | Next | Open a large grid with repeated artists, missing images and slow loads. Never display a stale image for another album. |
| ART-05 | Look up cover art online | No lookup provider. | Missing | Study | If an authorized provider is available, show candidates, provenance and an explicit destination. Offline behavior stays local. |

## Format Converter and encoders

Older MP3 encoding entitlements varied by edition. See the [version notes](README.md#which-winamp). Linux output availability depends on the local FFmpeg build. See [Winamp FAQ](https://winampheritage.com/faq) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| CONV-01 | Send one item to a format converter | Convert runs FFmpeg on the first audio stream. | Linux | Keep | Extract audio from a multi-stream video and verify the intended track, duration and absence of video. |
| CONV-02 | Encode FLAC and WAV | Both targets are offered. | Available | Keep | Decode the result, check the container, sample rate and expected channel layout. |
| CONV-03 | Encode MP3 and AAC | MP3 and AAC in M4A are offered. | Available | Keep | Check the actual codec and duration independently of the filename. Verify a missing encoder produces a clear error. |
| CONV-04 | Encode Ogg Vorbis and unprotected WMA | Opus output is available. These are separate encoders. | Missing | Later | Probe for each encoder and test one successful file plus the unavailable-encoder case. |
| CONV-05 | Convert a selection in one operation | Only one job can run at a time. | Missing | Next | Queue a folder, skip a conflict, cancel midway and keep completed files. Report skipped and failed items separately. |
| CONV-06 | Choose encoder parameters and save profiles | The converter relies on FFmpeg defaults. | Missing | Next | Compare two quality profiles, including sample rate and channel preferences. Check actual output with a separate probe. |
| CONV-07 | Choose a destination tree and filename rules | A single output name is selected manually. | Missing | Next | Preview artist, album and track directories, normalize invalid names and prevent path escapes and collisions. |
| CONV-08 | Preserve useful metadata during conversion | Metadata handling is implicit in FFmpeg. Artwork and tag compatibility are unverified across formats. | Partial | Next | Round-trip Unicode fields, track numbers, cover art and gain metadata. Explain discarded or invalidated fields. |
| CONV-09 | Monitor and cancel a conversion | A progress dialog supports cancellation and the staged output protects existing files. | Available | Keep | Cancel, retry and close during encoding. Verify output integrity, staging cleanup and uninterrupted playback. |
| CONV-10 | Add completed files to managed media | Successful conversions are added to the queue. | Partial | Later | Offer a library-only destination and an option to leave both collections unchanged. |

### Safe batch editing

Build a preview per file with its original signature, proposed changes, format and write status. Stage and verify each output independently. A cancellation between files must leave a truthful report of what changed. Include low space, read-only media, symlinks, hard links and a source edited while the dialog is open. Do not promise an all-or-nothing transaction across a directory.

For ATF, publish a small compatibility table as syntax is added. Parse expressions as data, cap recursion and output length, and never evaluate arbitrary code. Keep display text distinct from file destinations.
