# Video window, fullscreen and tracks

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

Use a short video with two named audio tracks and two subtitle streams, another video without audio and one audio-only file. Also test a stream with no duration. The [format matrix](formats.md) treats each container and decoder separately.

Check the Linux side in [`widgets.py`](../../widgets.py), [`linxamp.py`](../../linxamp.py), [`media.py`](../../media.py).

## 0.7.0 video controls

Press **Ctrl+P** to choose whether to show the first video frame automatically, keep the window open at the end or stop playback on close. **Keep the screen awake during video** requests a desktop [idle inhibitor](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Inhibit.html) during visible playback. Pausing, hiding the video or stopping releases it.

Press **F** in the video window to enter full screen. Move the pointer for playback, seek, time, volume and exit controls. The bar hides automatically. **Escape** returns to the window.

Right-click the video and choose **Load subtitles** to open a UTF-8 SRT or WebVTT file. Use **Subtitle delay** in milliseconds to correct timing. A positive value delays the text. **Remove subtitles** clears the file. **T** cycles embedded tracks. Selecting an embedded track clears external text. [Video tests](../../test_video_tools.py) cover timing, seeking, focus and window changes.

## Window and display preferences

The 5.8 changes included switches for disabling video and entering fullscreen automatically. Most LinxAmp behaviors below are currently fixed. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| VIDEO-01 | Open the video window on start | The first frame opens the window unless the app is in the tray. There is no preference. | Partial | Next | Test automatic and manual reveal, including first frame while hidden. |
| VIDEO-02 | Close the video window after playback | Stop or a track change resets and hides the video surface. | Partial | Next | Switch video → audio → video, verify no stale picture and check a future keep-open setting. |
| VIDEO-03 | Optionally stop when closing the video window | The window can be hidden without stopping sound. | Missing | Next | Compare Close and Alt+V with each policy. Avoid terminating playback on tray hide. |
| VIDEO-04 | Toggle the video window from the main player | Alt+V or the video button restores the current stream. | Available | Keep | Hide, wait while playback advances and restore at the current position. |
| VIDEO-05 | Use native, double-size and maximized views | The window is resizable. There are no explicit 1× and 2× commands. | Partial | Later | Set both sizes, respect screen bounds and restore the previous normal size. |
| VIDEO-06 | Fit the window to the source dimensions | The initial surface is 800 × 450. | Missing | Later | Test a vertical video, a small clip and a source larger than the monitor. |
| VIDEO-07 | Preserve picture proportions | The player requests square pixels and draws a centered aspect-preserving image. | Available | Keep | Use wide, portrait and anamorphic fixtures. Check for stretching and clipping. |
| VIDEO-08 | Override display aspect ratio | Only automatic fitting is available. | Missing | Later | Apply 4:3 and 16:9 to a test card and return to automatic sizing. |
| VIDEO-09 | Flip the video vertically for older drivers | No driver-specific flip control. | Missing | Archive | Record the legacy workaround. Require evidence of upside-down output before adding a switch. |
| VIDEO-10 | Synchronize output to display refresh | The playback clock and Qt frame display have no refresh override. | Missing | Study | Measure presentation and A/V drift at 24, 25 and 60 frames per second on matching and mismatched displays. |
| VIDEO-11 | Inhibit the screensaver during visible video | No explicit desktop inhibitor is requested. | Missing | Next | Acquire a desktop inhibitor only during visible playback and release it on pause, hide, stop, error or quit. |
| VIDEO-12 | Disable video support entirely | Hiding the video is possible but decoding can still occur. | Missing | Later | Verify an audio-only mode does not request video frames or open a surface. |

## Fullscreen and on-screen controls

Include a second display where available. Test both X11 and a native Wayland compositor. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| FULL-01 | Enter and leave fullscreen | F and double-click toggle. Escape restores normal or maximized state. | Available | Keep | Enter from both states and exit by keyboard and mouse. Preserve the active screen where possible. |
| FULL-02 | Enter fullscreen automatically | Fullscreen requires an explicit command. | Missing | Later | Start a new video, then a second one while hidden. Never steal the screen from a hidden session. |
| FULL-03 | Exit fullscreen on stop | Stop hides the widget. Fullscreen state on subsequent starts needs an explicit policy. | Partial | Later | Stop while maximized then fullscreen. Check the next file’s state and configurable reset. |
| FULL-04 | Use controls and an on-screen display while fullscreen | A context menu and temporary stream labels exist. No complete transport overlay. | Partial | Next | Show title, time, seek, volume and exit with mouse or keyboard. Hide after inactivity without covering captions. |
| FULL-05 | Control playback from the video surface | Right-click or Shift+F10 exposes playback actions. | Available | Keep | Use Play, Pause, Stop and fullscreen from the video window without focusing the main player. |
| FULL-06 | Preview a seek while paused | Arrow keys can display another paused frame. | Available | Keep | Compare frame timestamps after a seek and ensure sound remains paused. |

## Stream selection

The following controls document LinxAmp’s practical equivalents. Availability in historical Winamp installations depended on the input plugin and source. See [Winamp release history](https://winampheritage.com/version-history) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| TRACK-01 | Choose an audio track when the decoder exposes alternatives | A cycles local tracks. The menu shows a checked selection. | Linux | Keep | Switch languages while playing and paused, then resume and confirm the audible track. |
| TRACK-02 | Enable, select or disable available subtitles | T cycles embedded tracks including Off. Changes made while paused take effect on resume. | Linux | Keep | Check the next cue after each switch and verify no stale subtitle after Off. |
| TRACK-03 | Load sidecar subtitles explicitly | There is no file chooser for external captions. | Missing | Next | Test a user-selected UTF-8 subtitle file, its removal, offset changes and a malformed cue. |
| TRACK-04 | Use stream controls on network video | Adaptive playback uses default track selection. | Partial | Later | Inspect an HLS test stream with alternatives and disable controls clearly when selection is unavailable. |

### Regression sequence

Open video, pause, switch audio, advance five seconds, enable subtitles, enter fullscreen, hide the player in the tray and restore it. Resume and verify the language, frame, selected subtitle and playing position together. Open a second file while a menu for the first is still present. A late command from the old menu must leave the new file unchanged.
