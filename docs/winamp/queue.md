# Playlist Editor and Jump to File

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

The Playlist Editor controls the live list. LinuxWinamp’s Classic editor keeps editing that list even if a separate library window shows a saved playlist. Use two different lists in every focus test.

**0.4.0** implements the 14 items marked **Next** in these baseline tables. Read the [current controls](../../README.md#playlist-editing-and-requests) and [regression coverage](README.md#040-playlist-editing-and-requests).

Check the Linux side in [`classic_panels.py`](../../classic_panels.py), [`linuxwinamp.py`](../../linuxwinamp.py), [`jump.py`](../../jump.py), [`player.py`](../../player.py), [`playback_order.py`](../../playback_order.py).

## Selection, editing and cleanup

Check duplicates by row position and verify the underlying files remain unchanged after a list edit. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| EDIT-01 | Show or hide the editor | Alt+E toggles the Classic editor or opens the normal queue. | Available | Keep | Hide the panel while playing and restore it with the same active row. |
| EDIT-02 | Start a selected row | Enter and double-click play an entry. | Available | Keep | Select the second copy of a track and confirm its own index is active. |
| EDIT-03 | Select a range or disjoint rows | Ctrl and Shift selection work in the table and Classic editor. | Available | Keep | Extend a range, toggle one row off and move the remainder as a group. |
| EDIT-04 | Select all rows | Ctrl+A targets the focused list. | Available | Keep | Select all visible search results. The hidden rows and other panel remain untouched. |
| EDIT-05 | Clear the selection | Mouse and keyboard selection exist. Check command coverage across both menus. | Partial | Later | Provide a visible Select none action in both editors and keep playback running. |
| EDIT-06 | Invert selection | Ctrl+I complements the selection. | Available | Keep | Apply it twice, including to a filtered empty view. |
| EDIT-07 | Remove selected items | Delete removes references only. | Available | Keep | Remove one duplicate. Check the file, the other entry and the saved list. |
| EDIT-08 | Crop to selected items | Ctrl+Delete keeps the selected subset after confirmation. | Available | Keep | Try Cancel, then confirm. Preserve any hidden rows and the order of survivors. |
| EDIT-09 | Clear or start an empty playlist | Clear exists. Ctrl+N creates a named playlist instead. | Available | Keep | Clear the live list with a library window open. The saved playlist stays intact. |
| EDIT-10 | Find and remove dead entries | Locate file repairs one missing source. There is no bulk cleanup. | Missing | Next | Preview missing local paths, exclude web URLs and unavailable volumes, confirm and rescan. |
| EDIT-11 | Remove duplicate entries | Duplicates are preserved deliberately. | Missing | Next | Preview repeated locations, keep the first by default and handle a currently playing later copy explicitly. |
| EDIT-12 | Physically remove selected files | There is no delete-from-disk command. | Missing | Study | Design a separate opt-in trash action with a file preview. Cancel must preserve every file and list entry. |
| EDIT-13 | Show file information for a selection | Alt+3 opens the first selected local item, with editing where supported. | Available | Keep | Open a nonplaying file and verify its own tags and technical details. |
| EDIT-14 | Change one playlist entry’s location or displayed name | Locate file repairs missing paths across collections. Per-row overrides are absent. | Partial | Next | Retarget one copy in a saved list without retagging the file or changing another list. |
| EDIT-15 | Refresh extended information on demand | Imports and startup scan metadata. No selected-row refresh action. | Missing | Next | Change a tag externally and refresh two selected rows without interrupting playback. |
| EDIT-16 | Drag a selection to a new position | Table and Classic editor support reordering. | Available | Keep | Move two nonadjacent items across the current row. Preserve relative order and playback position. |
| EDIT-17 | Move up or down by keyboard | Alt+Up and Alt+Down move selected rows. | Available | Keep | Repeat at both boundaries. Never drop or duplicate an entry. |
| EDIT-18 | Send a selection to either end | Move to top and bottom have keyboard actions. | Available | Keep | Move a filtered selection and verify nonmatching positions stay fixed. |
| EDIT-19 | Sort by displayed title | The regular table sorts by heading. The Classic editor lacks the matching sort menu. | Partial | Next | Sort accented names and duplicates in both interfaces. Resolve ties stably. |
| EDIT-20 | Sort by filename | Title sorting can use tags. No dedicated basename sort. | Missing | Next | Use two files whose tags and names sort in opposite orders. |
| EDIT-21 | Sort by path then filename | No dedicated path sort. | Missing | Next | Sort identical basenames under different directories. Keep the audible item. |
| EDIT-22 | Reverse the list | Ctrl+R reverses the live or saved list. | Available | Keep | Reverse twice to restore row order, including duplicates. |
| EDIT-23 | Randomize list order | Ctrl+Shift+R changes the physical order. | Available | Keep | Check the multiset and the current occurrence. Playback shuffle stays independently switchable. |
| EDIT-24 | Show row numbers and pad with zeroes | The number field is optional. Width padding is absent. | Partial | Later | Switch between 99 and 100 entries and check number width and Classic clipping. |
| EDIT-25 | Configure page and wheel scroll increments | The viewport determines the step. | Missing | Later | Test a one-line and a page-sized increment with fractional scaling. |
| EDIT-26 | Estimate total and selected playing time | The regular list totals known durations of visible rows. Selection totals and Classic coverage are incomplete. | Partial | Later | Select two known lengths and an unknown stream. Distinguish the known sum from an exact total. |

## Find and play

Core Jump to File and the extended dialog varied by install. Keyboard differences are in the [shortcut map](shortcuts.md). See [archived Winamp help](https://winampheritage.com/help) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| JUMP-01 | Search the active playlist from anywhere | J or F3 focuses the Queue filter in the regular layout and opens a separate search in Classic. | Available | Keep | Browse another collection and find a queue entry using two words in reverse order in both layouts. |
| JUMP-02 | Choose a match without using the mouse | In Classic, the search accepts arrows, page keys, Enter and Escape. The regular filter uses Down or Up to enter the results table. | Available | Keep | Page through results, play a duplicate and cancel a second search without changing tracks. |
| JUMP-03 | Locate a particular playlist position | Classic search accepts # followed by a row number. | Available | Keep | Use #2, #0 and an out-of-range value. An invalid target must never trigger the first song. |
| JUMP-04 | Move a search result after the playing item | Ctrl+Enter in the Classic dialog moves the chosen queue occurrence. | Available | Keep | Choose a later duplicate while paused. Playback remains paused and the selected occurrence is next. |
| JUMP-05 | Keep the search in the active skin | Classic search follows the chosen colors. | Available | Keep | Change skin, open search and check input focus, text contrast and selection. |
| JUMP-06 | Reveal a result in the editor without playing | There is no dedicated Show entry action. | Missing | Next | Reveal the exact occurrence from search, highlight it and leave playback alone. |
| JUMP-07 | Choose the Enter and double-click actions independently | Both default to playing a result. | Missing | Later | Bind Enter to enqueue and double-click to play. Confirm text input still behaves normally. |
| JUMP-08 | Keep the dialog open after an action or toggle it with J | Successful actions close the dialog. | Missing | Later | Keep it open for three requests, then close with the hotkey when focus allows. |
| JUMP-09 | Choose result order, exclusions, cap and typing delay | Scanning is incremental in list order with fixed behavior. | Partial | Later | Filter a very large list while changing the query. A stale scan must never replace new matches. |
| JUMP-10 | Remember search window and button preferences | There are no JTFE-specific display preferences. | Missing | Later | Restore position, visibility, labels and font safely on a smaller display. |

## One-off requests in Jump to File Extra

The [0.5.2 preview](../../README.md#one-off-requests) adds named lists, opt-in startup loading, Library and Smart View actions, favorites and missing-file repair (REQ-07–10). The table records the 0.2.0 baseline.

JTFE was a bundled extension in older distributions. Its removal was announced in the 5.8 beta. Treat the independent request queue as an optional feature with its own interaction design. See [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| REQ-01 | Queue a track without editing the source list | Q currently moves a queue row or inserts a copy from another collection. | Partial | Next | Add C while A plays in A,B,C. Hear A,C,B with the editor still showing A,B,C. |
| REQ-02 | Toggle a request with Q or Alt-click and optionally accept a middle click | Q is already assigned to Play next. | Missing | Next | Add and remove the second of two equal paths without changing the other request. |
| REQ-03 | Show each request’s position in search and playlist | No request numbers are rendered. | Missing | Next | Reorder three requests. Confirm their badges change immediately in both places. |
| REQ-04 | Reorder, remove and clear pending requests | No independent manager. | Missing | Next | Remove a middle request and clear the remainder without stopping the current track. |
| REQ-05 | Return to the expected successor when requests finish | Shuffle prioritization exists only within the modified live list. | Missing | Next | Resume the saved sequential or shuffled successor, handling deletion while a request plays. |
| REQ-06 | Choose what happens on playlist replacement | Replacing the list resets normal play order. | Missing | Next | Clear requests by default or retain compatible requests under an explicit setting. Never resolve a stale row index. |
| REQ-07 | Save, reload or seed a request list on startup | Named playlists store media lists only. | Missing | Later | Round-trip three requests in order and handle a missing startup list gracefully. |
| REQ-08 | Send library items or saved searches to the request manager | Add to queue means append to the current playlist. | Missing | Later | Insert at the front or end in selection order, optionally begin now and keep the source view. |
| REQ-09 | Show a separate manager or library view and favorite request lists | No JTFE panel exists. | Missing | Later | Edit one shared request list from both surfaces. A saved favorite remains a copy. |
| REQ-10 | Highlight missing paths and follow external file changes | Automatic failure handling and manual Locate file exist. | Missing | Later | Mark a removed file, leave offline network shares undecided and clear the mark after repair. |

### Proposed queue model

Give each live occurrence a stable identity within its list, even if its location is repeated. Keep upcoming requests separate from that list. When the first request fires, remember the ordinary successor by identity. If the successor disappears, resolve the next surviving item using the existing play order. An explicit Stop or list replacement cancels a stale handoff. Keep **Move after current** available as a separate command.

Test the policy before binding Q differently. Preserve the existing key by default until the user can choose the extended behavior. Check stop-after-current, manual skip, queue exhaustion, failed media and shuffle history at every boundary.
