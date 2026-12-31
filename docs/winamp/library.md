# Local Media, Smart Views and watched folders

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

Start with a small local collection containing two artists, two albums with the same title, a compilation, a video and an untagged track. Add a station to the playlist. The station should remain usable when the browser is restricted to local audio.

Check the Linux side in [`media.py`](../../media.py), [`player.py`](../../player.py), [`columns.py`](../../columns.py), [`state.py`](../../state.py), [`linxamp.py`](../../linxamp.py), [`classic.py`](../../classic.py).

## 0.7.0 album browser

Open the Library and choose **Browse album covers** from its menu. Search by album, artist or codec, select a cover and narrow the tracks with **Search within album**. Smart Views now include codec, file size in bytes, lossless status, composer, podcast name, feed and episode ID. An unknown codec can leave the lossless field empty.

In **Library preferences**, enable **Remember searches for each view** to keep independent queries. Set **Expire history after (days)** to remove old history entries while retaining ratings and play counts. Zero turns expiry off.

Try `[%artist% - ][%tracknumber%. ]%title%[ (%album%)]` under **Title format**. Brackets make a group optional. Use **Insert field** to choose tokens, **Preview** and **Without tags** to check missing fields, or **Reset** to return to built-in titles. Changing the display format leaves files and tags untouched. See the [Library tests](../../test_library_features.py).

## Collection and browsing

The original Media Library also hosted history, bookmarks, devices, discs, downloads and online services. Each has its own section in this inventory. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Media Library](https://www.meggamusic.co.uk/winamp/docs/help/The_Media_Library.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| LIB-01 | Show or hide the library | Alt+L opens the collection or toggles the Classic library. | Available | Keep | Browse while a separate Playlist Editor continues to show the live queue. |
| LIB-02 | Add media directly to Local Media | Opening or adding files also populates the library. There is no independent library-only scan. | Partial | First | Index a folder without changing the queue, selected track, pause state or playback position. |
| LIB-03 | Send selected playlist rows to Local Media | Played or added sources often already exist there. | Partial | Next | Remove a track from Library only. Add it back from the queue without a duplicate or playback restart. |
| LIB-04 | Remove entries or clear the collection | Library removal affects membership only. | Available | Keep | Clear a filtered set after confirming the count. Recheck files and saved lists after restart. |
| LIB-05 | Build a local metadata index | A SQLite tag cache accelerates repeated scans. Membership lives in the saved state. | Linux | Keep | Open a large library with a cold cache, a warm cache and after deleting only the cache. User data survives. |
| LIB-06 | Defer loading the library database | The player restores paths first and reads tags in the background. | Partial | Later | Measure startup with the library closed and a deferred-load option. Opening it should immediately show progress. |
| LIB-07 | Browse Audio and Video separately | The library is a mixed collection. | Missing | First | Filter by type, exclude streams and distinguish an audio-only MP4 from an actual video. |
| LIB-08 | Narrow a collection by artist, album and genre | Text search and sortable columns exist. Linked browser panes are absent. | Missing | First | Select a genre and artist, then an album. Show only matching tracks and make every filter reversible. |
| LIB-09 | Browse albums by cover and open album details | Current cover art is available. There is no album grid. | Missing | Next | Group by album artist and album, preserve disc order and keep identically named albums distinct. |
| LIB-10 | Show an information pane alongside a selection | Alt+3 opens one local item in a dialog. | Missing | Next | Inspect a nonplaying album and switch selections while its cover loads. Never replace the playing track. |
| LIB-11 | Use Artist when Album Artist is blank | Both fields are read separately. | Missing | Next | A compilation with explicit album artist remains grouped. Apply fallback only on missing data without writing tags. |
| LIB-12 | Search library text while typing | The search index normalizes case and accents and refreshes as tags arrive. | Available | Keep | Match a newly read album, an accented title and a date. Clear while the scan is in progress. |
| LIB-13 | Remember a query for each view | Changing collections clears the query. | Missing | Next | Switch between two saved searches and return after restart. Each retains its own filter if enabled. |
| LIB-14 | Refine a set of matching albums with another search | Only one text query is available. | Missing | Next | Apply a track search within a selected album and clear that refinement independently. |
| LIB-15 | Tune the search delay | Background batching is built in. There is no user-controlled delay. | Partial | Later | Type rapidly in a large collection and check that only the latest query populates results. |
| LIB-16 | Choose play or enqueue on Enter and double-click | The enqueue preference applies outside the live queue. | Available | Keep | Check both mouse and keyboard with a multi-selection and a playing queue. |
| LIB-17 | Play a complete view from a selected result | Named playlists copy visible results. A library activation normally starts one location. | Partial | Next | Start at result three, continue to result four and retain the original filtered view. |
| LIB-18 | Choose the visible detail columns | Columns, Reset and Hide empty columns apply across collections. | Available | Keep | Toggle genre and disc number. Switch to a station-only list and recover the columns on return. |
| LIB-19 | Choose how neighboring columns resize | Qt and Classic implement their own sizing. | Partial | Later | Try independent, adjacent and proportional resize on a small display and on high DPI. |
| LIB-20 | Configure the library navigation tree | Tabs and Classic controls replace the tree. Icon, row height and activation rules are absent. | Partial | Later | Test keyboard focus, a right-click without navigation and a compact layout with long translations. |
| LIB-21 | Customize list appearance | Colors and menus follow the skin. Dedicated row, font and scrollbar preferences are incomplete. | Partial | Later | Check alternating rows, selection contrast, long names and keyboard cues under two themes. |
| LIB-22 | Choose a Send To destination from the library | Named lists and queue actions exist. The destination menu is fixed. | Partial | Later | List available destinations once and hide unavailable device or converter targets. |

## Dynamic views and query editor

The Winamp query syntax is a compatibility reference. The proposed first editor uses structured conditions. Saved queries must never execute user-provided SQL or scripts. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Smart View query examples](https://www.fortcollinsfolkdance.org/winamp-configuration-for-folk-dance-music-management/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| SMART-01 | Create, name, edit and delete a live query | Saved results are snapshots. | Missing | First | Save a four-star view, change one rating and watch the result enter or leave without recreating the view. |
| SMART-02 | Use built-in Smart View presets | No dynamic presets. | Missing | First | Supply unrated, most played, recently added, never played and recently played examples. Test empty and populated libraries. |
| SMART-03 | Combine rules with AND, OR and negation | Search matches ordinary text only. | Missing | First | Group two artists with OR and require an album with AND. Check parentheses, negation and no matches. |
| SMART-04 | Compare numbers, dates and durations | No typed query editor. | Missing | First | Compare 9 with 10 numerically, a 4:30 duration as time and a rolling date using a fake clock. |
| SMART-05 | Match text, prefixes, suffixes and missing tags | Normal search supports part of this without stored field rules. | Missing | First | Test contains, starts with, ends with, empty, accented text and a literal quotation mark. |
| SMART-06 | Include ratings, play counts and last-play time | Depends on [listening statistics](history.md). | Missing | First | Include an unplayed track explicitly and check equality on the threshold day. |
| SMART-07 | Use technical and extended metadata in a view | Only a subset is indexed. | Missing | Next | Filter by location, codec or bitrate, file size, lossless state, composer and podcast metadata as those fields become available. |
| SMART-08 | Order and rearrange saved views | There is no Smart View collection. | Missing | Next | Move the middle of three views, restart and verify each name, filter and order still match. |
| SMART-09 | Open results as a playlist | Saving visible rows produces a snapshot only. | Missing | Next | Play the current view, then change a rating. The browser refreshes and the playing copy keeps its order. |
| SMART-10 | Enter advanced textual queries | There is no Winamp query parser. | Missing | Study | Publish the supported grammar and give exact parse errors. Compare accepted expressions with equivalent editor conditions. |

## Watch Folders and scanner policy

Automatic removal needs a trustworthy completed scan. Removing a watch should leave existing items alone by default. See [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| WATCH-01 | Add, edit and remove watched roots | Folder import is a one-time scan. | Missing | First | Register two nested roots, change one, remove the other and avoid duplicate library entries. |
| WATCH-02 | Rescan now | Reimport checks known paths but can also append to the queue. | Missing | First | Detect a new, changed and removed file in one pass. Preserve playback, saved lists and ratings. |
| WATCH-03 | Rescan on launch | Known paths are rechecked. New siblings are undiscovered. | Missing | First | Add a file while closed and compare a restart with startup scanning off and on. |
| WATCH-04 | Periodically rescan on a chosen interval | No scheduled library scan is available. | Missing | First | Simulate a long scan and two timer ticks. Allow one scan at a time and cancel on shutdown. |
| WATCH-05 | Remove files that disappeared from a watched folder | Removal is manual. | Missing | First | Distinguish a deleted file, a permission failure and a disconnected drive. Offer a reviewable change set only for a complete scan. |
| WATCH-06 | Choose whether played media is added automatically | Queue imports populate the library before playback. | Partial | Next | With auto-add off, open a file from the desktop and leave library membership unchanged. |
| WATCH-07 | Choose whether to import metadata or infer missing tags | Tags are read automatically with a filename fallback. | Missing | Next | Test full tags, missing artist and fully untagged files. Compare folder-based, heuristic and disabled inference. |

## Import, export and migration

Keep database interchange distinct from importing an M3U file or copying LinxAmp’s private profile. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp release history](https://winampheritage.com/version-history).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| DB-01 | Import an iTunes library XML export | Windows playlist repair exists. The XML database format is unsupported. | Missing | Next | Preview resolved and missing files, duplicate records, ratings and lists. Allow cancellation before merge. |
| DB-02 | Export the library to a compatible XML database | Playlists can be exported individually. | Missing | Next | Round-trip Unicode metadata, list membership and play statistics through a clean profile. Report unsupported fields. |
| DB-03 | Back up the library and restore it to another installation | The Linux profile has atomic state snapshots, catalog files and a disposable metadata cache. | Linux | Keep | Restore a copy on a different path. Check playlists, favorites and offline stations, then rebuild the cache. |

### First end-to-end example

Create **Liked but overlooked**. Include local audio with at least four stars and either no qualifying play or a last play older than 30 days. Sort by oldest play with never-played tracks first. Make a separate static playlist from the results.

1. With the clock fixed, prepare ratings 3, 4 and 5, plus one unrated file. Give the 4 a last play 31 days ago. Leave the 5 unplayed.
2. Expect the 5 then the 4. Start playback from the view. Once the 5 qualifies, it disappears from the view. The static playlist and the live queue still contain both entries.
3. Restart, add a new four-star file under a watched root and rescan. The new file appears once. Advance the clock by 31 days and verify the previously played song returns.
4. Unplug the test volume midway through a scan. Keep the last complete library, indicate the unavailable folder and retry when it is back.
