# Winamp keyboard map

[Inventory and delivery order](README.md) · [Current LinxAmp controls](../../README.md#familiar-controls)

This is a binding comparison for implementation. Read each key in the **focused window**. A key listed under Winamp is not necessarily a LinxAmp shortcut. Original assignments vary by plugin, release, keyboard layout and skin. The main sources are the [Winamp 5 shortcut table](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/), [another shortcut reference](https://note.com/yamazawa/n/nc015f6909e25?hl=en), [archived help](https://winampheritage.com/help) and [JTFE options](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

For current behavior, check [Window.shortcuts and eventFilter](../../linxamp.py), [the Classic editor](../../classic_panels.py), [JumpDialog](../../jump.py) and [Video](../../widgets.py). The tables use the [0.2.0 source](https://github.com/gabriel-moisa/LinxAmp/tree/v0.2.0) as their baseline. “Same” means the main action. Verify the edge cases in the linked topic before claiming an exact match.

In **0.4.1**, **Alt+W** toggles the Classic player while its tools stay open. Press it again in an open tool to bring the player back. **Ctrl+Alt+W** opens the skin menu, including **Manage skins**. The comparison below keeps the original baseline.

In **0.4.0**, press **Ctrl+Shift+J** in either layout to open Jump to track. Use **Alt+click** to toggle a request or enable **Q** or middle-click in **Requests**. **Q** defaults to **Play next**. Xfce may reserve Alt+click for window movement. See the [requests guide](../../README.md#one-off-requests).

## Main player and windows

| Winamp keys | Action | LinuxWinamp 0.2.0 |
| --- | --- | --- |
| Z / X / C / V / B | Previous, start or restart, pause toggle, stop, next | Same. Space also toggles playback. |
| Shift+V / Ctrl+V | Fade to stop / stop at end of item | Same outside text inputs. |
| Left / Right | Seek backward or forward five seconds | Same on seekable sources. |
| Up / Down | Adjust volume | Same outside navigation controls. |
| R / S | Repeat / shuffle | R cycles Off, Playlist and Track. S toggles shuffle. |
| Ctrl+T / Ctrl+J | Change the clock display / jump to time | Same. |
| J or F3 | Find an item | Focuses the Queue filter in the regular layout. Classic opens a search dialog. Enter plays in both. In Classic, Ctrl+Enter moves the result after the current track. |
| L / Shift+L / Ctrl+L | Play files, directory or location | Files and folder replace the queue. A URL is added and started. |
| Alt+3 | File information | Current or selected local file depending on focus. In 0.5.0, multiple selected tracks open [batch review](tags.md#050). |
| Alt+E / Alt+G / Alt+V / Alt+L | Editor, EQ, video, library | Classic toggles panels. In the regular UI a collection can be a tab and EQ is a tool window. |
| Alt+W | Toggle main player alone | The tray controls the group. No independent main-window binding. |
| Ctrl+W | Windowshade | Toggles the main compact view. A panel title also has a collapse gesture. |
| Ctrl+D / Ctrl+E | Double size / EasyMove | Scale is available via the Classic menu and size control. No EasyMove binding. |
| Ctrl+A / Ctrl+Alt+A | Always on top from player / playlist | No always-on-top command. Ctrl+A selects rows in list context. |
| Alt+S | Choose a skin | Ctrl+Alt+W opens the skin menu. |
| Ctrl+Tab | Cycle Winamp windows | No complete custom cycle. Check window-manager focus. |
| Alt+M / Alt+F | Minimize / open main menu | Same. Alt+Space can open a desktop-provided window menu. |
| Ctrl+P / F1 / Ctrl+F1 | Preferences, help, About | Settings and shortcuts are on Ctrl+P and F1. Build details are in F1. |
| Ctrl+H / Ctrl+Alt+B | History / bookmark current item | History is on Ctrl+H. Favorites is available from the UI. |
| Ctrl+Alt+N | Start another instance | Reuses the existing instance on the session bus. |
| Ctrl+K / Alt+K / Ctrl+Shift+K | Select, configure or toggle visualization plugin | No plugin host. Click the analyzer for spectrum or waveform. |

See [transport](transport.md), [windows](windows.md), [desktop controls](desktop.md) and [visualizations](visuals.md).

## Numeric keypad

| Key | Winamp behavior | LinuxWinamp 0.2.0 |
| --- | --- | --- |
| 4 / 5 / 6 | Previous / play / next | Same. |
| 1 / 3 | Move ten entries back / forward | Same. Test close to each end. |
| 7 / 9 | Rewind / advance five seconds | Same. |
| 2 / 8 | Lower / raise volume | Same outside editors. |
| 0 | Choose files | Same in the main player. |
| Ctrl+keypad 0 / Insert | Open location / directory in some versions | Use Ctrl+L and Shift+L. Verify historical assignments on the target build. |

Test the keypad separately with Num Lock on and off. A platform can deliver navigation keys instead of keypad numbers.

## Playlist Editor

**After 0.2.0** · In the current checkout, hold **Shift** and press **↑** or **↓** to extend the selection. Reverse direction to shrink it. In Classic, the first click anchors the range. With no selection, the range starts at the current queue position. The detached editor uses the same keys.

| Winamp keys | Action | LinuxWinamp 0.2.0 |
| --- | --- | --- |
| Enter / double-click | Play selected occurrence | Same for the live queue. Library activation may enqueue. |
| Up / Down / Home / End / Page Up / Page Down | Navigate entries and pages | Qt handles the table. The Classic panel has its own scrolling and selection rules. |
| Ctrl+A / Ctrl+I | All / complement selection | Same. Check filtered rows and a detached editor. |
| Delete / Ctrl+Delete | Remove selected / keep selected | Same. Cropping asks for confirmation. |
| Ctrl+N, clear-list shortcut in some builds | Empty the active list | Ctrl+N creates a named playlist. Use Clear for the live list. |
| Ctrl+O / Ctrl+S | Load / save the playlist | Ctrl+O opens the file picker. There is also Open playlist. Ctrl+S exports. |
| L / Shift+L / Ctrl+L | Add files / folder / location in the editor | Main bindings can play immediately. Use Add → Files or Folder for a noninterrupting append. |
| Ctrl+E | Edit an entry | Locate file repairs a missing path across collections. Per-entry overrides are absent. |
| Alt+3 / Alt+I | Inspect tags / bookmark | Alt+3 opens File Info or the selected group. Use Favorites to bookmark. |
| Alt+Up / Alt+Down | Move rows one step | Same. Ctrl+Alt+Home and Ctrl+Alt+End move selected items to the ends. |
| Alt+Delete | Remove missing items | No bulk cleanup binding. |
| Ctrl+Shift+1 / 2 / 3 | Sort by title, filename or full path | Regular table headings support field sorting. The three dedicated bindings are absent. |
| Ctrl+R / Ctrl+Shift+R | Reverse / randomize list order | Same for queue and named playlist, with hidden positions preserved under filtering. |
| Q / Alt-click in JTFE | Toggle or add a request | Q physically moves or inserts a Play next item. No independent request queue. |

See [Playlist Editor](queue.md), [saved lists](playlists.md) and [ratings and bookmarks](history.md). LinxAmp also uses Shift+F10 for the row menu, Ctrl+Shift+D for Dock all, Ctrl+F for library search and Alt+P for saved playlists. Do not assign a destructive clear command to a key already used for docking.

## Equalizer, video and visual plugins

* **Classic EQ.** The [more legible EQ table](https://note.com/yamazawa/n/nc015f6909e25?hl=en) associates 1 through 0 with raising bands, Q through P with lowering them, the backtick and Tab with preamp changes, N and A with power and automatic loading, S with presets and Ctrl+Alt+S with loading. Check a reference build before binding these keys. LinxAmp supports keyboard increments on a focused slider, numeric entry and double-click reset. Q, S and Tab have other uses elsewhere.
* **Modern Silver visualizer.** Open the drawer with Ctrl+Shift+K and press F11 for full screen. In the pop-out, Left and Right step through styles, R toggles random selection, and Esc leaves full screen. [Live styles and controls](visuals.md#live-styles)
* **Video.** LinxAmp uses F or double-click for fullscreen, Escape to return, A for audio, T for subtitles and Shift+F10 for the video menu. Alt+V changes visibility. These are Linux controls, with no promise that an arbitrary Windows input plugin used the same keys.
* **MilkDrop 2.** The [MilkDrop manual](https://www.geisswerks.com/hosted/milkdrop2/milkdrop.html) uses Space and Backspace for presets, H for a hard cut, R for random selection, L to load and Scroll Lock to hold the preset. Those keys belong to a focused visualization host. They must not override ordinary playback when the player has focus.

## Focus regression sequence

1. Open a file. Enter a search containing the letters Z, X, C, V, B, Q, R and S. Paste with Ctrl+V. Playback and queue order should be unchanged.
2. Select two rows, switch to another collection in a detached window and invoke the editor’s menu from the keyboard. Check which collection the command would affect before applying it.
3. Open Jump to File, type a query and press Enter during scanning. Change the query or close the dialog before a match arrives. No stale action may fire.
4. Repeat with a right-to-left locale, a non-US keyboard and the numeric keypad. Check physical EQ order and editing keys.
5. Under Xfce and GNOME, test a local shortcut with another app focused, then a media key. Only the intended desktop-level route should reach the background player.
