# Ratings, history and bookmarks

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

These are the first proposed library changes. A **favorite** is a quick link. A **rating** expresses preference on a five-star scale. A **play** is a listening event. Each should remain useful when the others are disabled.

Check the Linux side in [`player.py`](../../player.py), [`state.py`](../../state.py), [`columns.py`](../../columns.py), [`media.py`](../../media.py), [`linuxwinamp.py`](../../linuxwinamp.py).

## Ratings

The original library could store ratings locally and optionally write them to supported tags. The first proposed Linux implementation keeps them in the profile. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| RATE-01 | Set or clear a one-to-five star rating | Only Favorites is available. | Missing | First | Set 1, 3 and 5, then clear. After restart the last item is unrated and the file is byte-identical. |
| RATE-02 | Display and sort by rating | The column selector has no rating field. | Missing | First | Show the same stars in library, queue and named list. Sort both ways with unrated entries distinguishable. |
| RATE-03 | Edit ratings from the library | No star editor or rating command. | Missing | First | Use a mouse and keyboard on selected rows, including a duplicate path. Refresh all views without restarting playback. |
| RATE-04 | Customize the appearance of the rating column | No rating-specific display preferences. | Missing | Next | Check numeric and star presentation, screen reader text, narrow columns and high-contrast colors. |
| RATE-05 | Save a rating in supported file tags when requested | Editing ordinary tags does not write ratings. | Missing | Study | Offer explicit per-format support after round-trip tests. Declining a file write must keep the local rating. |

## Play tracking and history

The Local Library and the History component have related but distinct settings. Podcast resume offsets appear in the [release history](https://winampheritage.com/version-history). The [library query reference](https://www.fortcollinsfolkdance.org/winamp-configuration-for-folk-dance-music-management/) describes LASTUPD as the import or library modification time. Keeping the original addition time separately is a Linux proposal. The suggested Linux defaults below preserve today’s immediate recent list while enabling meaningful statistics. See [Library Preferences](https://www.meggamusic.co.uk/winamp/docs/help/Library_Preferences.htm) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| HIST-01 | Browse recent files and streams | Ctrl+H shows the latest 500 distinct locations after playback starts. | Available | Keep | Play A, B, A and attempt a bad file. Expect A then B and no failed start. |
| HIST-02 | Count plays of each item | Replays reorder History without incrementing a count. | Missing | First | Play one source twice from duplicate rows. A pause, seek or repeated position callback must not create another play. |
| HIST-03 | Record the last time played | Recent order exists without timestamps. | Missing | First | Use a controlled clock, qualify a play, restart in another time zone and show the same instant. |
| HIST-04 | Track library import and update time | The tag cache records file changes only. | Missing | First | Reimport or retag a file. Its original added date stays stable. Older entries with unknown dates stay unknown. |
| HIST-05 | Enable or disable tracking | History always updates after playback begins. | Missing | First | Disable tracking, play a song, restart and verify no new event, count or timestamp was written. |
| HIST-06 | Track local files and remote streams independently | Both feed the same recent list. | Missing | First | Disable stream history. Play a local file and a station and find only the file in new history. |
| HIST-07 | Wait a chosen number of seconds before counting | A positive playback position currently suffices. | Missing | First | Use a short threshold, pause midway, jump to the end and check only actual playing time is counted. |
| HIST-08 | Qualify by percentage of duration | Elapsed listening time is not accumulated. | Missing | First | Test a short track, seek forward and repeat a section. A live stream without duration must use a defined fallback. |
| HIST-09 | Count only fully completed playback | There is no completion-only mode. | Missing | Next | Distinguish a natural end from Stop, Skip, connection failure and a manual seek to the final second. |
| HIST-10 | Expire history after a chosen number of days | Recents have a size bound only. | Missing | Next | Expire old entries with a simulated clock. Retain ratings and independent lifetime counts. |
| HIST-11 | Clear History independently of library statistics | Removing recent rows is supported. Long-term statistics do not yet exist. | Partial | Next | Clear history with confirmation, restart and verify favorites, library membership and counters remain. |
| HIST-12 | Resume podcasts at a remembered position | The active queue index persists. No per-item progress bookmarks. | Missing | Next | Resume a partially played long file, ignore a finished one and handle a short replacement file. |

## Bookmarks

File and stream bookmarks are independent of timed resume positions. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Media Library](https://www.meggamusic.co.uk/winamp/docs/help/The_Media_Library.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| MARK-01 | Bookmark a local file or station | Favorites toggles membership for a location. | Linux | Keep | Favorite a local track and an offline station. Reopen, play and remove one without touching the source. |
| MARK-02 | Browse and play saved bookmarks | Favorites can be searched and sent to the queue. | Linux | Keep | Filter by station label and enqueue the matching item while another song plays. |
| MARK-03 | Edit a bookmark’s label and destination | Station labels are shared across lists and paths can be repaired globally. | Partial | Next | Relabel one bookmark, change its URL and confirm original playlist entries stay intact. |
| MARK-04 | Maintain ordered bookmark files | No dedicated bookmark editor or Winamp bookmark import. | Missing | Later | Round-trip an ordered set with Unicode names and duplicate targets. Preserve the old file on failure. |

### Proposed counting contract

1. Give each genuine playback start a session identity. Reuse it across pause, seek, stream metadata changes and automatic reconnect. A track repeat creates another session. Skip a failed start. Count each deck independently during an overlap.
2. Keep the recent list responsive on first confirmed playback. For statistics, propose **30 seconds or 50% of known duration, whichever comes first**. For live streams use time only. These are proposed Linux defaults. Users can change them. Document how the completion-only switch supersedes them.
3. Accumulate playing time with a monotonic clock. Exclude pauses, startup and buffering. Persist dates in UTC and convert on display. The displayed playback position is unsuitable as a listening timer.
4. Save user data separately from the rebuildable metadata cache. Preserve existing profiles and backups. Never infer counts or dates from old history order, file modification times or Favorites. Relocating a file should move its statistics, with a choice if the destination already has data.
5. Test at one tick below, exactly on and one tick above each threshold. Include delayed callbacks after Stop, a hidden player, a crossfade, replay, a failed state save, backup recovery and a station that reconnects three times.
