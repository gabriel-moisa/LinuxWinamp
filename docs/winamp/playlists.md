# Saved playlists, imports and file exchange

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

A saved playlist is a named snapshot. A [Smart View](library.md) is a rule that can change as the library changes. Test those separately. LinuxWinamp can also keep station labels and filter stations by country while offline.

Check the Linux side in [`playlists.py`](../../playlists.py), [`state.py`](../../state.py), [`player.py`](../../player.py), [`linuxwinamp.py`](../../linuxwinamp.py), [`columns.py`](../../columns.py).

## Playlist management

The [0.5.2 preview](../../README.md#saved-playlists) adds a cancellable folder import with a choice of playlists and a skipped-file count (LIST-05). The table records the 0.2.0 baseline.

Use a queue that is playing while opening or editing a different saved list. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| LIST-01 | Browse stored playlists | Alt+P opens the Playlists collection. | Available | Keep | Switch between three lists. The audio and live queue remain unchanged. |
| LIST-02 | Create a named list | Ctrl+N prompts for a name. | Available | Keep | Try a Unicode name, an empty name and an existing name with different capitalization. |
| LIST-03 | Save the active playlist in the library | Save queue as playlist copies current entries. | Available | Keep | Reorder one copy and verify the other stays unchanged. |
| LIST-04 | Import playlist files into the library | Import playlists and --import-playlist accept several files. | Available | Keep | Import the same list twice, then a different list of the same name. Preserve the running song. |
| LIST-05 | Import every playlist in a directory | The file picker allows multiple files. Folder scanning discovers media instead. | Missing | Next | Preview supported playlists in a nested directory. Skip corrupt lists with a count and support cancellation. |
| LIST-06 | Append selected media to an existing or new list | Add to playlist is available from a row menu. | Available | Keep | Append a noncontiguous selection including duplicates in display order. |
| LIST-07 | Drop files on a saved playlist | The Playlists tab accepts file and playlist drops. | Available | Keep | Drop a second playlist and check the target by name. Do not start playback. |
| LIST-08 | Rename and remove saved lists | The playlist menu supports rename and confirmed deletion. | Available | Keep | Rename the source of the playing copy and delete it. Playback and files survive. |
| LIST-09 | Open a stored playlist for playback | Play copies a named list into the live queue. | Available | Keep | Start a filtered list. Verify its order and that clearing the filter leaves playback alone. |
| LIST-10 | Append a stored list to current playback | Add to queue respects the visible subset. | Available | Keep | Append a station search to two local tracks and retain the current position. |
| LIST-11 | Save search results as a new list | Save results as playlist creates a fixed snapshot. | Available | Keep | Reopen after changing the query. Verify duplicate rows and original order. |
| LIST-12 | Open the results of a library view directly from the editor | Named and filtered lists are available. No live query source is exposed to the editor. | Partial | Next | Materialize the latest matching items in one operation without changing the saved rule. |
| LIST-13 | Remember playlist information and show list statistics | Saved names and contents persist. Summary statistics need a dedicated view. | Partial | Later | Show entry count, known duration and unknown items without connecting to stations. |
| LIST-14 | Link an external playlist and follow its changes | Import creates a private copy. | Missing | Later | Allow an explicit linked mode. Detect external edits, offer reload or save as copy, survive a missing mount. |

## Interchange

The Winamp guide names the six playlist suffixes below. XSPF is an extra LinuxWinamp exchange format. An XML import extracts media locations and labels only. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp release history](https://winampheritage.com/version-history).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| FILE-01 | Read and write M3U | Extended titles and durations are supported. Common Windows encodings are accepted. | Available | Keep | Round-trip local paths, one labeled stream, duplicate entries and a title containing a comma. |
| FILE-02 | Read and write UTF-8 M3U8 | Saved lists and live streaming manifests have different workflows. | Available | Keep | Test accented and non-Latin names locally, then open a remote HLS URL through playback. |
| FILE-03 | Read and write PLS | Numbered file, title and duration fields are supported. | Available | Keep | Load unordered numbered entries and one unknown duration, export and reload. |
| FILE-04 | Import ASX playlists | The first usable reference is selected from alternatives. | Partial | Next | Check titles, fallback paths, relative locations and unsupported nested behavior. |
| FILE-05 | Import WPL playlists | Media source entries and titles are extracted. | Partial | Next | Load a sequence with file paths and a URL. Ignore unrelated timing instructions. |
| FILE-06 | Import Winamp3 B4S | Locations and names are extracted. | Partial | Next | Read legacy names, escaped file URLs and a broken location without losing later items. |
| FILE-07 | Save relative paths for portable lists | Children of the export folder use relative locations. | Available | Keep | Move the export folder and albums together. Verify other absolute locations stay absolute. |
| FILE-08 | Move Windows lists to another computer | Drive and share paths can resolve by local directory suffix. Locate file repairs unresolved entries. | Linux | Keep | Test backslashes, UTF-16, an ambiguous match and a manual repair across collections. |
| FILE-09 | Generate a readable HTML track list | Only machine-readable playlist export exists. | Missing | Later | Export a numbered page with totals. Escape title markup, hide private paths by default and open offline. |
| FILE-10 | Retain entry-specific metadata | Stream labels currently belong to URLs across collections. Local titles come from tags. | Partial | Later | Import the same URL with two different labels and preserve each on explicit per-row export. |
| FILE-11 | Expand a folder referenced from a playlist | Direct folder imports recurse. Embedded folders need a distinct compatibility test. | Unverified | Later | Use one directory entry, one file and a subdirectory. Prevent recursion loops and preserve deterministic order. |

## Playlist search in Modern and Bento

These behaviors also have value in the LinuxWinamp regular interface. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| FILTER-01 | Filter the playlist in place | The Search box filters as you type without a Modern skin. | Linux | Keep | Match common accents and mixed case, then clear the query and recover the same list. |
| FILTER-02 | Play a result or edit multiple matches | Double-click, selection and filtered edits are available. | Available | Keep | Select the second matching duplicate. Play or move it and leave hidden rows in their slots. |
| FILTER-03 | Move matching tracks to either end or behind the current item | Move actions and Play next target the selection. | Available | Keep | Check the resulting order in the full list and confirm the current track remains audible. |
| FILTER-04 | Clear the search and restore the whole playlist | Escape clears search. The Classic editor also offers a separate J search. | Linux | Keep | Run a slow search, clear it mid-scan and wait. Late matches must stay discarded. |

### File exchange fixtures

* Keep an album inside the export directory, a second album outside it, a missing Windows path and two files differing only by case. Use disposable files throughout.
* Exercise both **Save playlist** (entire collection) and **Save results as playlist** (visible subset). Interrupt an export, edit the destination in another process and verify existing contents survive.
* For [XSPF](https://xspf.org/spec), test an inherited base URL, alternate locations, whitespace and multiline filenames. A playlist import should make zero requests to the referenced radio servers.
* With many thousands of stations, verify that changing volume can reuse the saved catalog and that a damaged state snapshot can be recovered with its own matching catalog.
