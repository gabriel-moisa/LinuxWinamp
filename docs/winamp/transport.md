# Player, transport and play order

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

The reference is the Winamp main window, including Classic controls. Here “playlist” means the current list under playback. LinuxWinamp labels it **Queue**. A separate list of one-off requests is covered under [Jump to File](queue.md).

Check the Linux side in [`linuxwinamp.py`](../../linuxwinamp.py), [`player.py`](../../player.py), [`playback_order.py`](../../playback_order.py), [`media.py`](../../media.py), [`classic_panels.py`](../../classic_panels.py).

## Open, add and hand off

Paths can come from the file manager, a dialog or another instance. Cancellation should leave a playing song alone. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| OPEN-01 | Open one or more files | L and Ctrl+O replace the queue on the first successful batch. | Available | Keep | Cancel, then open two tracks and hear the first in the new list. |
| OPEN-02 | Play a folder tree | Shift+L recursively discovers known extensions. | Available | Keep | Include a nested album and an unrelated document. Only media appears. |
| OPEN-03 | Append files without restarting playback | Add → Files and the Classic editor append. | Available | Keep | Append two duplicates while paused. Both appear and the position holds. |
| OPEN-04 | Append a directory | Add → Folder queues a tree in the background. | Available | Keep | Play, pause and seek during a slow scan. |
| OPEN-05 | Open a network location | Ctrl+L appends an HTTP(S) URL and starts it. Other protocols depend on the input system in Winamp. | Partial | Next | Reject a malformed URL without losing the previous queue. |
| OPEN-06 | Remember and clear recently opened URLs | Playback history exists. The location dialog has no recent list. | Missing | Next | Offer opt-in recall, exclude credentials and make Clear survive restart. |
| OPEN-07 | Drop on the player to play, on the editor to add | Drops currently append or target a named list. | Partial | Next | Drop on each surface in both UIs. Preserve the current append behavior as a choice. |
| OPEN-08 | Open a saved playlist | Open playlist accepts several [formats](playlists.md). | Available | Keep | Load mixed streams and files with a relative path and a repeated row. |
| OPEN-09 | Choose play or enqueue for external items | Settings includes enqueue on double-click. | Available | Keep | Send two files to the running instance in each mode and check the queue. |
| OPEN-10 | Sort a batch at load time | Folders use case-insensitive ordering. There is no global sort switch for a picked batch. | Partial | Later | Compare a reversed file selection with sorting off and on. Leave saved list order intact. |
| OPEN-11 | Specify an assumed extension for ambiguous files | GStreamer probes content. There is no user override. | Missing | Later | Show the detected format of a suffixless file. Document a safe fallback when detection fails. |

## Playback and display

Try each action once on a local seekable file and once on a live station where applicable. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| PLAY-01 | Previous and next | Z and B step through the active list. | Available | Keep | Move across both ends manually and check the active row and title. |
| PLAY-02 | Start, restart or unpause | X restarts a playing track of known duration and resumes a pause. | Available | Keep | Check all three states and make sure a live stream never seeks to zero. |
| PLAY-03 | Pause and resume | C or Space toggles playback. | Available | Keep | Pause for five seconds. Resume from the same place with a single audio output. |
| PLAY-04 | Stop immediately | V stops the audio engine. | Available | Keep | Stop while playing and during a connection attempt. No delayed audio returns. |
| PLAY-05 | Fade out and stop | Shift+V ramps down before stopping. | Available | Keep | Measure the output falling to silence. Restart at the saved volume. |
| PLAY-06 | Stop after the current track | Ctrl+V arms a one-shot stop. | Available | Keep | Arm and cancel once, then re-arm during repeat and verify a single stop at the boundary. |
| PLAY-07 | Seek with the position bar | Both interfaces offer a seek control. | Available | Keep | Preview, release and verify the actual timestamp. Change tracks mid-drag without seeking the new one. |
| PLAY-08 | Step backward and forward | Left and Right seek by five seconds. | Available | Keep | Test near zero, near the end and with playback paused. |
| PLAY-09 | Go to a timestamp | Ctrl+J accepts seconds or clock notation. | Available | Keep | Try 90, 1:30, 1:02:03 and invalid 1:65. Invalid input leaves position unchanged. |
| PLAY-10 | Switch between elapsed and remaining | Ctrl+T and the Classic counter toggle the display. | Available | Keep | Check the sign, an hour-long track, unknown duration and restart. |
| PLAY-11 | Show the active title and player state | The caption, Classic display and list highlight track playback. | Available | Keep | Move to a duplicate and verify title, row, pause and stop indicators stay consistent. |
| PLAY-12 | Report bitrate, sample rate and mono or stereo | Classic lights and numeric fields use available metadata. | Available | Keep | Alternate tagged mono, stereo and unknown sources. No stale numbers remain. |
| PLAY-13 | Change volume with keyboard and slider | Up and Down outside the table change volume by five points. | Available | Keep | Reach both bounds, then focus the table and ensure the same keys navigate. |
| PLAY-14 | Adjust left/right balance | Player and EQ share a balance value. | Available | Keep | Use stereo test tones to check left, center and right at a private output. |
| PLAY-15 | Mute without losing the volume setting | Mute is separate from master gain. | Available | Keep | Mute, change volume, unmute and check the new level across restart. |
| PLAY-16 | Use compact transport in Windowshade | The Classic strip has miniature transport buttons. | Available | Keep | Operate each button at normal and double scale without expanding the main player. |
| PLAY-17 | Use the numeric keypad for transport | Keypad actions include ±10 rows, seek, volume and open. | Available | Keep | Run through [the key map](shortcuts.md) with focus outside an input field. |

## Automatic progression

Preserve the distinction between changing playback order and physically rearranging the list. See [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| ORDER-01 | Advance to the next track automatically | Playback stops at the last item when repeat is off. | Available | Keep | Play two short files through to silence. Check the final active item. |
| ORDER-02 | Repeat the playlist | R cycles through repeat modes. | Available | Keep | At the last item, check exactly one transition back to the first. |
| ORDER-03 | Repeat a single track | Track repeat handles the one-song case. | Available | Keep | Observe two loops and then skip manually to another track. |
| ORDER-04 | Shuffle playback without moving the list | The player tracks entry identity and previous choices. | Available | Keep | Use duplicates, insert a file, move one row and go back twice. Each entry is eligible once per pass. |
| ORDER-05 | Control how much a shuffle changes between passes | No equivalent of Shuffle Morph. | Missing | Later | Document a variability control. Verify both extremes with seeded runs and no lost entries. |
| ORDER-06 | Keep manual advance enabled across songs | Stop after current is temporary. | Missing | Next | Enable manual advance with repeat off and then on. Confirm stop versus single-song repeat and restore the preference. |
| ORDER-07 | Continue past unreadable media | A bounded skip loop handles local failures on automatic advance. Manual selection shows the error. | Partial | Next | Exercise a missing file, a corrupt file, then a good file. An entirely bad list must stop even with repeat. |

### Transition cases

For each new play-order feature, test a queue of `[A, B, A, C]`. Start the **second** A, queue B as a request, move the first A and remove C during playback. Verify the audible track, editor selection, displayed position, desktop metadata and eventual successor separately. Include the same sequence with a pending stop and during a crossfade.
