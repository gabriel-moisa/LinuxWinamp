# LinxAmp windows and controls

## Classic controls in 0.4.1

* Open **Ctrl+Alt+W → Manage skins**, choose a folder and select a skin. Previewing leaves the active skin in place. Import a copy, apply it, rename it and remove it. Verify the source is unchanged and playback continues.
* With the EQ and playlist open, press **Alt+W**. Both tools stay where they were. Try it again with all tools detached. **Alt+W**, the **Main window** item on any panel and one tray click each restore the player. Closing the last visible tool brings the main player back automatically. Hiding only the main player lasts for the current session.
* On a shaped skin, try a transparent cutout and the visible portion of a control at 125% and 167%. Check both compact and full size. The Library and Thinger use compatible generic frame artwork when available.
* Try a long Romanian title, a track lasting over an hour and a lossless track above 999 kbps. Check that the clock, last digit and unit labels remain readable.

## Earlier window features

Version 0.3.0 includes the [Media Library](README.md#030-media-library), the early FLAC seek fix, keyboard range selection and new controls for Classic windows. The [inventory](windows.md) keeps the original 0.2.0 comparison.

## Try it alongside your player

With the [runtime dependencies](../../README.md#install-from-a-checkout-on-linux) available, run `./linxamp.py --preview` from the checkout or `linxamp --preview` from an installed package. Skip **--preview** to use your regular player and library.

Open your own `.wsz` from **Skins**, or pass its path after **--preview**. Preview mode starts with a fresh profile unless you have already used it, including with 0.3.0~dev2. **F1** identifies the preview and its display backend. **Ctrl+Q** closes it. A second launch with **--preview** addresses the same preview on a desktop session bus.

* Settings, playlists and the library live under `~/.config/linxamp-windows-preview/linxamp/` by default. Local skins use `~/.local/share/linxamp-windows-preview/linxamp/skins/`. Custom XDG roots work too. The preview has its own data, configuration, state and cache directories. The [profile migration](../../README.md#settings-and-backups) for an earlier LinuxWinamp preview happens independently of the regular profile.
* The preview shares the desktop bus and has a separate tray icon and MPRIS name. Its media control identity is **LinxAmp Preview**. Your desktop chooses which player receives global media keys. Configure the optional GNOME extension from the regular player.
* Keep **--preview** as the first option. Launching the application normally, including after installing its Debian package, uses the regular player profile. Older builds can discard new fields. Back up the entire profile before changing versions. Editing a file’s tags still writes to that file.

## Five checks you can see

1. **EQ size.** Set **Scale → 125%**. Dock the EQ to the left of a tall playlist, pull it away, then repeat. With room on screen, a default EQ stays **344 × 145** logical pixels even beside a **455 × 550** playlist. Double-click the lower-right resize handle to clear a manual size.
2. **Different scales.** Choose **Scale → Module scale → Equalizer → Custom** and enter **167**. Change the player to 175%, detach the EQ and reattach it. Save a layout, switch layouts and reload it. The EQ keeps its choice. **Follow player scale** links it again. Ctrl+wheel adjusts a separately scaled module when the pointer is over it.
3. **Selection.** Click row 10, hold **Shift** and press **↓** twice. Rows 10–12 are selected. Press **↑** three times while holding Shift to select 9–10. Continue beyond the visible rows to scroll. The playing track and volume stay unchanged. Try it again with the playlist detached. Repeated paths keep separate row selections.
4. **Tray.** With the Xfce Status Tray enabled, click the icon once to hide the group and again to restore it. Middle-click pauses or resumes. Right-click opens the menu. The regular player and preview can be controlled independently. If the panel goes away for good, hidden windows return.
5. **Fine controls.** Right-click a title bar or use **Alt+Space** with a panel focused. Try the options below, a rapid double-click on a button, a press followed by release outside a button and the compact controls on the Library and Thinger.

## Menus and gestures

| Where | Behavior |
| --- | --- |
| **Scale** | A check marks the chosen setting. **On screen** shows the current rendered percentage. **Automatic** fits the group. The player remembers the requested zoom while space is limited. The list views can shrink temporarily before the entire group has to shrink. |
| **Scale → Module scale** | Set a value from 100% to 400% for the EQ, Queue, Library or Thinger. A separately scaled panel keeps its size when it joins a group, subject to screen limits. |
| **Layouts → Keep size when docking** | Off by default. Turn it on to prevent the playlist or library from stretching to a shared edge. Otherwise a single drag can match an edge and detaching restores the previous size. A manually resized module keeps the new size. |
| **Layouts → Snap distance** | X11 and XWayland start at 18 logical pixels. Select a distance or turn proximity snapping off. You can still drop directly on a panel. Shift bypasses snapping. Ctrl keeps the dragged size. Escape cancels a drag on these backends. |
| **Centering in 0.5.1** | Drag a panel above or below another panel. If the centers are horizontally separated by at most 10% of the target width, the dragged panel centers itself. For a 550-pixel target, try 55 pixels on either side and then 56. Hold Ctrl to bypass centering. |
| **Side docking** | Drag next to either side of a 200-pixel-high target. Both tops align at offsets from −20 to +20 pixels, including with **Keep size when docking**. At 21 pixels the top correction stops. Stretching a list to fit a shared edge still follows the size preference. Ctrl bypasses both corrections. |
| **Layouts → Drag from blank areas** | Moves a docked group or a single detached tool from an unused area. The title still works. Sliders and buttons retain their own actions. Off by default. |
| **Layouts → Dim inactive titles** | Dims just the inactive title area. Buttons remain legible. Off by default. |
| **Classic controls** | Keep the small shortcut bar visible or show it on hover. Turn hints and track numbers on or off. Open playlist menus on press or on release. The default is release. |
| **Always on top** | Requests a window-manager hint for the player and detached tools on X11 and XWayland. Native Wayland leaves this choice to the compositor. |
| **Dock / Dock all** | Double-click a detached title to dock it. **Ctrl+Shift+D** rejoins the group. On X11 and XWayland a reopened tool comes forward. It keeps its previous position unless the screen is too small or the other panels completely cover it. |

On native Wayland, drag the panel onto a target or use **Dock**. The compositor chooses top-level positions and can consume Escape during a drag. Releasing outside a target can still detach the panel. A saved scale is independent of the monitor’s own display scaling. The [desktop guide](../../README.md#winamp-classic-skins-and-windows) explains when the player starts on XWayland.

### Docking feedback and EQ visibility in 0.3.1

Each joining edge gets a short arrow centered on the part that will touch. The marker follows the skin or custom accent. Releasing the mouse or cancelling the drag clears it.

To check the EQ on XWayland, set the scale to **125%** and put a **455 × 290** playlist on the right of a player and EQ stack. Detach the EQ, close it, reopen it, then drop it under the player. Close and reopen it again. The empty slot should show the desktop when closed and the EQ should return immediately, with the playlist stationary. Check the actual desktop as well as clicks. A stale window shape can hide a panel that still responds to input.

### Recovering an older oversized EQ

A selection of **125%** could result in an EQ measuring **1304 × 550** after it snapped alongside a playlist. The old code stretched a fixed panel to match the list’s height and scaled its width proportionally. Only the playlist and library can stretch across arbitrary edges now. An unmodified EQ may still match the player alone.

On the first load of an older custom layout, an EQ or Thinger **above 400%** with the correct aspect ratio and a dimension equal to a saved list dimension can be reset to the player scale. This also applies to named layouts. A deliberately oversized legacy panel with the same geometry can match this rule. Resize it once after the repair if needed. New saves record the size format. Independent module scales and stored sizes from before docking take precedence.

## What changed since the inventory

* **CLASSIC-09–11, CLASSIC-13–14** cover title dimming, the shortcut bar, tooltip visibility, when playlist menus open and track numbering. The Linux shortcut actions remain documented in the [keyboard map](shortcuts.md).
* **WIN-03, WIN-07–09** cover snap distance, independent EQ scale, always-on-top support and dragging from unused space.
* **WIN-01–02, WIN-04–06, WIN-11–12, EDIT-03** gain regression checks for movement, docking, resizing, compact controls, screen fitting, tray restore and keyboard range selection.
* **WIN-10** covers hiding the main player independently with **Alt+W**. [Modern Silver](modern-silver.md) is built in. External Modern and Bento skin packages and custom skin cursors remain separate work.

## Repeat the checks

Use a test session and a local skin. The [window tests](../../test_windows.py), [EQ regression](../../test_docking.py) and [selection tests](../../test_selection.py) can run without a display. The [Xfce test](../../test-xfce.sh) uses a private X server. The [bus test](../../test-mpris.sh) starts the two players on a private session bus and checks remote activation, playback and separate saved playlists.

```bash
QT_QPA_PLATFORM=offscreen LINXAMP_TEST_SINK=1 dbus-run-session -- python3 -B -m unittest -v test_windows test_docking test_selection
./test-mpris.sh
./test-xfce.sh /path/to/your-skin.wsz
```
