# Modern Silver comparison guide

[Player guide](../../README.md#modern-silver) · [Window behavior](windows.md) · [Release checklist](roadmap.md#060--linxamp-and-full-screen-visualizations)

Use **Ctrl+Alt+W → Modern Silver**, choose **100%** scale and restore **Default** under **CONFIG → Color Themes**. For a side-by-side comparison use English labels and the original colors. Save an existing custom layout first. The three arrangements are under **Options → Layouts → Modern Silver**.

The visual reference is the silver Winamp Modern desktop skin. The [Winamp Modern++ source](https://github.com/WACUP/Winamp-Modern-Skin/tree/14771ed2fa4960055a478f924d0a22d74dd966a8/xml) supplies the [player layout](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/player-normal-group.xml), [CONFIG drawer](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/configdrawer.xml) and [color groups](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/color-presets.xml). See [graphics and attribution](../../modern_art/README.md). LinxAmp draws the controls in Qt and uses its existing playback engine.

## Seven reference views

| View | How to check it | Coverage |
| --- | --- | --- |
| 1. Player, playlist and Library | Choose **Media Library**. Check the two 354-pixel faces across the top. Select a track, filter with Search and try Clear Search, Play, Enqueue and Hide Info. | [Library navigation and actions](../../test_modern_library.py). Select a different track while playing and click its cover. Resize Album Art, then use Up and Down to follow the selection. |
| 2. Embedded video | Play a video. Open **VIDEO/VIS**, switch to video, detach, dock, resize and enter full screen. Stop or switch to an audio track. | [Video and playback](../../test_modern_silver.py). Playback continues across detach and dock. The visualizer returns when video ends. |
| 3. Audio CD | Compare the Library frame, navigation and track table with a local album. | The CD drive page, Rip and Eject actions remain [separate device work](devices.md). |
| 4. Internet radio | During a stream choose **View → Station Info**. Check station, genre, bitrate, current song, reconnect status and Copy URL. | [Live station metadata](../../test_modern_station.py). The legacy service directory and news pages are unavailable. |
| 5. EQ preset list | Open **CONFIG → Equalizer → PRESETS → Browse presets…**. Select a name, cancel, then reopen and load it. | [EQ controls](../../test_modern_eq.py) and [preset checks](../../test_equalizer.py). Factory curves start at 0.0 dB preamp. Imported and saved curves keep their values. |
| 6. Player alone | Hide PL, ML and CONFIG. At 100% the minimum player is 354 × 164. Widen it and check the clock, kbps, kHz, stereo, ticker, analyzer, transport and right edge. | [Resize and control tests](../../test_modern_silver.py). The LCD EQ indicator toggles processing. CONFIG controls visibility. |
| 7. Wide display | Choose **Visualizations**. Open **View → Visualizations → Aurora** and select **Audio** in the Library. Check the centered EQ, artist and album filters and track information. | At 100% the wide preset uses an 807 × 394 player, a 116-pixel EQ and a 349-pixel Library. Explicit Library sizes take precedence. The [nine live styles](visuals.md#live-styles) follow the current track. Press F11 to check them in full screen. Try the [supported MilkDrop and AVS presets](visuals.md#modern-silver-in-043) in the drawer and in full screen. |

## Bento layout

Choose **Options → Layouts → Bento** in Modern Silver. The player spans the top of
the window, with the Library on the left and the playlist editor on the right.
The three panels share the active queue, playback engine and keyboard controls.
Drag either lower panel out of the window to detach it. Dock it again to return
to the split. Choose a Modern Silver arrangement to change back. Save any custom
arrangement under **Layouts → Save layout** before switching.

## Static Modern skins

Use **Ctrl+Alt+W → Manage skins → Import copy** to inspect a local `.wal`.
The preview shows the actual controls. Choose **Use skin** to apply the copy.
You can also open a package directly with `linxamp /path/to/skin.wal`.
The package supplies the player face below the LinxAmp title bar and menus.
The equalizer, playlist, Library, compact mode and visualizer keep their
Modern Silver controls.

This is a static subset of the Winamp Modern format. LinxAmp reads ZIP members
in memory. It rejects packages containing MAKI, scripts, external references,
XML includes, extra layouts or unsupported controls before switching skins.
Skins that depend on scripts cannot run here. The accepted files are
`skin.xml` in UTF-8, local PNG and BMP files, and optional plain text notes.
Put them at the archive root or inside one shared folder. The archive limit is
8 MB, with up to 128 entries, 12 MB unpacked and 128 KiB for the XML.

For a small example, put this `skin.xml` beside your own `face.png`,
`play.png` and `pressed.png` and ZIP those four files as `Example.wal`.

```xml
<WinampAbstractionLayer version="1.3">
  <skininfo><author>Example</author></skininfo>
  <elements>
    <bitmap id="panel" file="face.png"/>
    <bitmap id="play" file="play.png"/>
    <bitmap id="down" file="pressed.png"/>
  </elements>
  <container id="main">
    <layout id="normal" w="354" h="129" background="panel">
      <text display="time" x="10" y="12" w="62" h="20"/>
      <text display="songname" x="80" y="12" w="-90" relatw="1" h="20"/>
      <button action="play" image="play" downimage="down"
              x="10" y="80" w="32" h="32"/>
    </layout>
  </container>
</WinampAbstractionLayer>
```

- The face fills a 354 × 129 logical pixel area at the minimum player width.
  Use `x`, `y`, `w`, `h` for rectangles. With `relatx` or `relatw` set to
  `1`, the parent width is added to that coordinate. The vertical equivalents
  are `relaty` and `relath`. Rectangles must fit their parents, including at the
  widest player size. Without relative coordinates the whole design scales.
- Use `bitmap` source rectangles to crop sprites, `layer` for images, and
  `group` for nested positioning. A `group` with an ID and no children
  refers to a matching `groupdef`. Images can use `alpha` from 1 to 255 and
  a bitmap ID as an alpha `mask`. Transparent button pixels ignore clicks.
- A `button` or `togglebutton` can set `hoverimage`, `downimage` and
  `activeimage`. Supported actions are `prev`, `play`, `pause`, `stop`,
  `next`, `eject` (open files), `mute`, `shuffle`, `repeat`, `eq`, `playlist`,
  `library` and `vis`. Each command can appear once.
- A `text` control can display the live `songname` or `time`, one of each.
  Set `color` as `#RRGGBB`, `fontsize` in pixels and `align` to `left`,
  `center` or `right`.

[Synthetic package and layout tests](../../test_wal.py) exercise two scales,
alpha masks, hover and pressed states, the Bento split and rejection paths.

## Other checks

- **0.6.0** · Compare **320 Hz**, **Balance**, **Crossfade**, **ON**, **AUTO** and **PRESETS** in both the docked and detached EQ. Hover over the main transport, menus, visualizer, library and compact player. Each target should use the current theme’s accent. Change colors and repeat. Hovering over a playlist row should leave the playing track and keyboard selection intact. [Control tests](../../test_modern_controls.py) · [Playlist tests](../../test_modern_playlist.py)

- **0.6.0** · Open **VIDEO/VIS**, choose [Pulse Ring](visuals.md#live-styles) and press **F11**. On a 4K or ultrawide display the ring stays round. Use **←** and **→** to switch effects. Press **Esc**, move the floating visualizer to another display and press **F11** again. Return to the player with **Esc** and **Reattach Visualizer**. The song and queue should stay in place.

- **0.5.2** · Open **CONFIG → Equalizer** at 130% in **Good Ol' Winamp**. Check the original recessed tracks and slim silver grips. Select **Full Bass & Treble**. Its full name should fit above **ON**. Hover over **320 Hz** to see **320 +0.0 dB** and a green mark on that slider. Move away and click the restored name to reopen the preset menu. Check again with the EQ detached.

- **0.5.1** · Open **CONFIG → Equalizer** and load **Rock**. Check the slider marks, the frequency labels and the preset name. Hover over **PREAMP** and turn the wheel one step up. The display should read **PRE +0.5 dB**. Hold **Shift** and turn one step down for **+0.4 dB**. Double-click the slider, then move away to see **Rock** again. Repeat over a band in the detached EQ at 100% and 130%. Check both ends of the scale and confirm the tooltip leaves the frequency labels visible. [Wheel and tooltip tests](../../test_eq_input.py)
- Toggle **ON** and **AUTO** independently. Turn on crossfade and use the arrows to reach **12 s**. Drag balance left and right to see the percentage, then double-click to center it. Check the indicators in both **Good Ol' Winamp** and the default silver theme. [Drawer tests](../../test_modern_eq.py)

- **0.5.2** · Play a track and compare the seek and volume sliders in the main window and WindowShade. Widen WindowShade to show its seek bar. Switch from **Good Ol' Winamp** to **Blues** and then **Amethyst**. The grips and filled lines change from green to blue to violet. Try a custom accent and return to **Original colors** to restore blue. [Slider tests](../../test_modern_controls.py)

- **0.5.0** · Hover over the LCD's EQ, Repeat and Shuffle buttons. Only the target should light up. Detach the visualizer, then drag off **Reattach Visualizer** before releasing. The window stays detached until you click the button. Check that the Library, Album Art and Station Info side rails are continuous. [Detached control tests](../../test_detached_controls.py)

- **0.5.0** · Select **Good Ol' Winamp** at 130% and compare the standard playback controls with the compact bar. Press Play, drag off the button and release. The rim should change without covering the symbol or triggering playback. Repeat at 100%, 125%, 150% and 200%. Check that the [clock and controls](../../test_modern_controls.py) stay inside their bounds. Widen WindowShade to expose the extra controls and check the background behind **ON TOP** and **COLORS**.
- In the EQ, check the crossfade time, frequency labels and translated options. In the playlist, check that the duration stays visible beside a long title. In the Library, check the top and bottom of the toolbar icons. Change the desktop scale while keeping the skin at 130%.
- **0.4.5** · Choose **Good Ol' Winamp** at 130% zoom. Look for a dark, inset lower edge below the transport controls and a curved opening around **CONFIG**. Click its label or arrow, detach the EQ, resize the player and dock the EQ again. Both lower corners should follow the outline. Check the menu text, VIDEO/VIS, bitrate, sample rate and scrolling title at 125%, 130% and 150%. The player draws the lit dots from the original ticker font separately at fractional zoom.
- [Menus](../../test_modern_menus.py) follow the focused window. Use **Alt+F**, Left and Right on the main player, a detached playlist and the Library. **View** has the six module shortcuts and adds Station Info for streams. Open **File** for local file details. **Alt+A** opens the current album cover.
- [LCD meters](../../test_modern_lcd.py) follow the [four-mode sequence](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/scripts/visualizer.m). Click the analyzer to cycle through spectrum, scope, stereo VU and off. Right-click to change bar speed, peak speed, scope style, smoothing and the [wide BEAT display](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/scripts/beatvisualization.m). At 100% the BEAT strip appears at 530 pixels. With audio playing, move balance fully right to silence the left meter. Turning off the small analyzer leaves an open visualizer running.
- [Video and Aurora](../../test_modern_vis.py) share playback with the player. Open the empty video page with **Alt+V** and return to visuals with **Ctrl+Shift+K**. The TV control uses Open URL. The native Aurora effect responds to bass, midrange and treble. It stops drawing when paused or hidden.
- [CONFIG → Options](../../test_modern_eq.py) includes VIS BUTTON. Use the scroll arrows or the mouse wheel to reach Misc. Hold **Ctrl+Alt+Shift** and click the analyzer to mirror the LCD for this session.
- [Load EQ preset](../../test_modern_tools.py) follows the EQ panel’s scale. Try arrow keys, Enter, Escape, double-click and the scrollbar. Laptop Speakers and Headphones keep their distinct curves.
- [WindowShade](../../test_modern_shade.py) has separate 25-pixel strips for player and playlist. Double-click the title bar to return. Check seek, long titles, hour-long tracks and progressive controls as the strip widens.
- [Playlist](../../test_modern_playlist.py) preserves selection and track position through resize. Check a large queue, repeated items, scroll thumb drag and the footer buttons.
- [Themes](../../test_modern_eq.py) include Default and 66 additional Winamp Modern variants. Check the text on highlighted rows as well as the main player and drawer. Try **Good Ol' Winamp** and **BubbleGum**, then return to Default.

## Remaining visual differences

The main title reads **LinxAmp**. Qt draws localized text, title labels, menus and dialogs. Font availability, fractional zoom and desktop scaling can change the pixels. The Library uses LinxAmp's media types, metadata and Smart Views. Its navigation icons and the fallback cover differ from the Windows player. External player faces use the [static subset](#static-modern-skins). Bento is a built-in layout. MAKI scripts and arbitrary Bento packages are unsupported.
