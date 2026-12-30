# Modern Silver comparison guide

[Player guide](../../README.md#modern-silver) · [Window behavior](windows.md) · [Release checklist](roadmap.md#043--visualizations-and-album-art)

Use **Ctrl+Alt+W → Modern Silver**, choose **100%** scale and restore **Default** under **CONFIG → Color Themes**. For a side-by-side comparison use English labels and the original colors. Save an existing custom layout first. The three arrangements are under **Options → Layouts → Modern Silver**.

The visual reference is the silver Winamp Modern desktop skin. The [Winamp Modern++ source](https://github.com/WACUP/Winamp-Modern-Skin/tree/14771ed2fa4960055a478f924d0a22d74dd966a8/xml) supplies the [player layout](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/player-normal-group.xml), [CONFIG drawer](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/configdrawer.xml) and [color groups](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/color-presets.xml). See [graphics and attribution](../../modern_art/README.md). LinuxWinamp draws the controls in Qt and uses its existing playback engine.

## Seven reference views

| View | How to check it | Coverage |
| --- | --- | --- |
| 1. Player, playlist and Library | Choose **Media Library**. Check the two 354-pixel faces across the top. Select a track, filter with Search and try Clear Search, Play, Enqueue and Hide Info. | [Library navigation and actions](../../test_modern_library.py). Select a different track while playing and click its cover. Resize Album Art, then use Up and Down to follow the selection. |
| 2. Embedded video | Play a video. Open **VIDEO/VIS**, switch to video, detach, dock, resize and enter full screen. Stop or switch to an audio track. | [Video and playback](../../test_modern_silver.py). Playback continues across detach and dock. The visualizer returns when video ends. |
| 3. Audio CD | Compare the Library frame, navigation and track table with a local album. | The CD drive page, Rip and Eject actions remain [separate device work](devices.md). |
| 4. Internet radio | During a stream choose **View → Station Info**. Check station, genre, bitrate, current song, reconnect status and Copy URL. | [Live station metadata](../../test_modern_station.py). The legacy service directory and news pages are unavailable. |
| 5. EQ preset list | Open **CONFIG → Equalizer → PRESETS → Browse presets…**. Select a name, cancel, then reopen and load it. | [EQ controls](../../test_modern_eq.py) and [preset checks](../../test_equalizer.py). Factory curves start at 0.0 dB preamp. Imported and saved curves keep their values. |
| 6. Player alone | Hide PL, ML and CONFIG. At 100% the minimum player is 354 × 164. Widen it and check the clock, kbps, kHz, stereo, ticker, analyzer, transport and right edge. | [Resize and control tests](../../test_modern_silver.py). The LCD EQ indicator toggles processing. CONFIG controls visibility. |
| 7. Wide display | Choose **Visualizations**. Open **View → Visualizations → Aurora** and select **Audio** in the Library. Check the centered EQ, artist and album filters and track information. | At 100% the wide preset uses an 807 × 394 player, a 116-pixel EQ and a 349-pixel Library. Explicit Library sizes take precedence. Spectrum, Waveform and Aurora respond to live audio. Try the [supported MilkDrop and AVS presets](visuals.md#modern-silver-in-043) in the drawer and in full screen. |

## Other checks

- **0.4.5 in development** · Choose **Good Ol' Winamp** at 130% zoom. Look for a dark, inset lower edge below the transport controls and a curved opening around **CONFIG**. Click its label or arrow, detach the EQ, resize the player and dock the EQ again. Both lower corners should follow the outline. Check the menu text, VIDEO/VIS, bitrate, sample rate and scrolling title at 125%, 130% and 150%. The player draws the lit dots from the original ticker font separately at fractional zoom.
- [Menus](../../test_modern_menus.py) follow the focused window. Use **Alt+F**, Left and Right on the main player, a detached playlist and the Library. **View** has the six module shortcuts and adds Station Info for streams. Open **File** for local file details. **Alt+A** opens the current album cover.
- [LCD meters](../../test_modern_lcd.py) follow the [four-mode sequence](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/scripts/visualizer.m). Click the analyzer to cycle through spectrum, scope, stereo VU and off. Right-click to change bar speed, peak speed, scope style, smoothing and the [wide BEAT display](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/scripts/beatvisualization.m). At 100% the BEAT strip appears at 530 pixels. With audio playing, move balance fully right to silence the left meter. Turning off the small analyzer leaves an open visualizer running.
- [Video and Aurora](../../test_modern_vis.py) share playback with the player. Open the empty video page with **Alt+V** and return to visuals with **Ctrl+Shift+K**. The TV control uses Open URL. The native Aurora effect responds to bass, midrange and treble. It stops drawing when paused or hidden.
- [CONFIG → Options](../../test_modern_eq.py) includes VIS BUTTON. Use the scroll arrows or the mouse wheel to reach Misc. Hold **Ctrl+Alt+Shift** and click the analyzer to mirror the LCD for this session.
- [Load EQ preset](../../test_modern_tools.py) follows the EQ panel’s scale. Try arrow keys, Enter, Escape, double-click and the scrollbar. Laptop Speakers and Headphones keep their distinct curves.
- [WindowShade](../../test_modern_shade.py) has separate 25-pixel strips for player and playlist. Double-click the title bar to return. Check seek, long titles, hour-long tracks and progressive controls as the strip widens.
- [Playlist](../../test_modern_playlist.py) preserves selection and track position through resize. Check a large queue, repeated items, scroll thumb drag and the footer buttons.
- [Themes](../../test_modern_eq.py) include Default and 66 additional Winamp Modern variants. Check the text on highlighted rows as well as the main player and drawer. Try **Good Ol' Winamp** and **BubbleGum**, then return to Default.

## Remaining visual differences

The main title reads **LinuxWinamp**. Qt draws localized text, title labels, menus and dialogs. Font availability, fractional zoom and desktop scaling can change the pixels. The Library uses LinuxWinamp's media types, metadata and Smart Views. Its navigation icons and the fallback cover differ from the Windows player. Only the bundled skin is supported here. The renderer does not execute MAKI scripts or import arbitrary Modern or Bento packages.
