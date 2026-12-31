# Desktop integration, hotkeys and preferences

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

The Windows versions used Explorer, the taskbar, the notification area and native control APIs. LinxAmp uses desktop entries, the session bus, MPRIS, Qt and desktop-specific tray support. A Linux alternative can satisfy the listening workflow even when the Windows interface has no direct counterpart.

Check the Linux side in [`desktop.py`](../../desktop.py), [`tray.py`](../../tray.py), [`gnome_click.py`](../../gnome_click.py), [`linux_session.py`](../../linux_session.py), [`launcher.py`](../../launcher.py), [`linxamp.py`](../../linxamp.py), [`languages.py`](../../languages.py), [`update.py`](../../update.py).

## 0.7.0 desktop controls

Open **Ctrl+P → Global shortcuts**. Check **Enable custom shortcuts**, focus a command and press a key combination. Backspace clears a binding. You can enable **Register media keys** independently. Both options start off. Save the dialog to apply the bindings. On X11 another application may already own a key. On Wayland, the [GlobalShortcuts portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html) and your desktop control approval. If registration fails, local controls and MPRIS remain available.

Use **Ctrl+Tab** and **Ctrl+Shift+Tab** to move between visible windows. In a skin, **Tab** and **Shift+Tab** outline each control and expose its accessible name. Press **Enter** or **Space** to activate it, **Esc** to leave it, or use arrows on sliders. Hold **Shift** for smaller steps, including 0.1 dB on the EQ.

**Ctrl+P → File manager actions** adds per-user commands to Nautilus Scripts, Dolphin and Thunar Send To. They leave your double-click associations unchanged. The same actions work from a terminal, including with an existing player.

| Command | Action |
| --- | --- |
| `linxamp --play -- "Album"` | Replace the queue and play. |
| `linxamp --enqueue -- "Song.flac"` | Append, preserving playback. |
| `linxamp --insert -- "Song.flac"` | Insert after the current track. |
| `linxamp --enqueue-play -- "Album"` | Append and play the first addition. |

See the [desktop tests](../../test_next_desktop.py) and [remote command checks](../../test-mpris.sh).

## Launching and file associations

**0.6.0** uses `linxamp.desktop` in the application menu. Its hidden compatibility entry, `linuxwinamp.desktop`, preserves defaults previously assigned to LinuxWinamp. [Upgrade instructions](../../README.md#update-linxamp) cover both packages and per-user installations. On a private desktop, check that a previously associated track opens in LinxAmp and a format assigned to another player stays with that player.

**0.4.4** introduced the optional [file association chooser](../../README.md#commands-and-file-associations) with every box initially empty. The [desktop launcher](../../launcher.py) omits a blanket MIME list because file managers can use registered applications as [fallback defaults](https://specifications.freedesktop.org/mime-apps/latest/default.html). The player remembers that it offered the choice, so upgrades leave a dismissed prompt closed.

**0.4.5** suggests the first 11 audio rows, from MP3 through APE, on first launch. Playlists and video start unchecked. If you saw the prompt in 0.4.4, open **Settings (Ctrl+P) → File associations → Choose file types…** and click **Common audio**. The Settings dialog starts with an empty selection. **Common audio** replaces any selection with the same 11 rows. Click a checkbox, format name or group name to toggle it. The arrow controls expansion independently.

Only **Set as default** asks [GIO](https://docs.gtk.org/gio/method.AppInfo.set_as_default_for_type.html) to register the checked formats for the current user. [The handler](../../file_associations.py) verifies the result and reports failures. The 11 suggestions cover 17 MIME records including aliases. **Skip**, **Esc** and closing the window preserve existing defaults. The player never reapplies selections on startup.

On desktops where `audio/x-m4b` is a subtype of `audio/mp4`, GIO can use the M4A handler for M4B audiobooks that have no explicit default. An explicit M4B choice takes precedence. The suggested selection writes no M4B entry.

The [Windows setup guide, screen 9](https://support.winamp.com/winamp-desktop-player-for-windows) separates audio, playlist and video formats. LinxAmp suggests its own set of 11 audio rows. The table retains the 0.2.0 baseline.

Use a temporary profile, a private session bus and a disposable desktop-entry directory. Keep the system’s default player under user control. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| SHELL-01 | Offer file types to the desktop | A desktop entry and MIME list provide Open With actions. | Linux | Keep | Validate the entry and open an audio file, a video and a playlist through it with spaces and Unicode in each path. |
| SHELL-02 | Choose all, no, audio or video associations | The desktop controls default apps. There is no category selector. | Partial | Later | Show registered MIME groups and open the desktop’s default-app mechanism on request. |
| SHELL-03 | Reclaim file associations at startup | The player leaves existing defaults in place. | Missing | Archive | Verify a normal launch has no effect on a competing default handler. |
| SHELL-04 | Run a background Winamp Agent at login | No persistent agent is installed. | Missing | Archive | Verify a normal install and quit leave no unrequested helper running. |
| SHELL-05 | Select separate icons for media and playlist files | A single app icon is installed. File icons follow the desktop. | Missing | Later | Compare file-manager behavior on Xfce and GNOME without replacing shared icon-theme files. |
| SHELL-06 | Offer folder actions in the file manager | A folder can be passed as a launch argument. No dedicated Play and Enqueue context actions. | Partial | Next | Add an opt-in file-manager integration. Check folders with spaces, multiple files and leading hyphens. |
| SHELL-07 | Choose external play versus enqueue | The player settings include enqueue on double-click. | Available | Keep | Open a second file through the launcher with an active session. Compare replacement and appending. |
| SHELL-08 | Enqueue and play or insert after current from the shell | Play next exists inside the UI only. | Missing | Next | Define explicit one-shot commands, preserve item order and leave the default setting unchanged. |
| SHELL-09 | Send files to the running player | D-Bus activation reuses one instance and can pass an activation token. | Linux | Keep | Launch again from a second working directory. Resolve paths before forwarding and keep one player. |
| SHELL-10 | Allow multiple independent instances | One instance per session bus is expected. | Missing | Study | If added, isolate profiles, bus names, settings writes and media controls. Concurrent saves must not overwrite one another. |
| SHELL-11 | Register playlist and command URLs | Ordinary file URLs and HTTP(S) work. No special Winamp command scheme is registered. | Partial | Later | Test only explicitly supported schemes. Treat unknown command URLs as data and explain rejections. |

## Taskbar and tray controls

See [Linux tray interactions](../../README.md#tray-clicks) for desktop differences. Always test loss of the host while the window is hidden. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.9.2 and 5.9.1 changes](https://www.techspot.com/downloads/3-winamp-full.html).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| TRAY-01 | Show the player in the taskbar and tray | Qt manages normal windows. A tray icon appears when a host is available. | Linux | Keep | Start with and without a host. Closing must always leave either a usable restore path or a clean exit. |
| TRAY-02 | Hide, show and control playback from the tray | On Xfce, left-click toggles visibility, middle-click toggles playback and right-click opens commands. | Linux | Keep | Use actual pointer events in a private panel. Confirm actions and playback while hidden. |
| TRAY-03 | Control playback from a notification-area menu | There are Previous, Next, Play/Pause, Stop, Files, Settings and Quit commands. | Linux | Keep | Open the menu while playing, pause, reopen and resume. Verify exactly one action per click. |
| TRAY-04 | Choose icon, taskbar-only or tray-only behavior | Close-to-tray is configurable. Host placement and icon selection have no complete preference set. | Partial | Later | Test all supported combinations with a disappearing panel. Never leave a hidden player inaccessible. |
| TRAY-05 | Use separate tray button icons and icon packs | There is a single menu-based icon. | Missing | Later | Evaluate independent icons on a willing host and retain a single accessible fallback. |
| TRAY-06 | Show track position and a scrolling title in the taskbar | The window caption carries the title. Position and scrolling are not independent desktop options. | Partial | Later | Verify long titles, stream updates and row changes with desktop animation disabled. |
| TRAY-07 | Yield always-on-top while another app is fullscreen | Always-on-top is not implemented. | Missing | Later | Check fullscreen focus and restore the requested state only after the other app exits fullscreen. |

## Keyboard, remote commands and accessibility

See the [key-by-key map](shortcuts.md) for focus-sensitive conflicts. Linux media control behavior follows the [MPRIS Player interface](https://specifications.freedesktop.org/mpris/latest/Player_Interface.html). See [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| KEY-01 | Use conventional focused playback shortcuts | Common Classic player and editor commands are mapped. | Available | Keep | Exercise the same keys in the main window, playlist, EQ and editable text fields. |
| KEY-02 | Handle desktop transport keys | MPRIS exposes standard playback commands. The desktop decides which player receives a media key. | Linux | Keep | With the player hidden, send play, pause, resume, stop and track navigation through a private bus. |
| KEY-03 | Remote seeking and state changes | MPRIS offers Seek, SetPosition, volume, repeat and shuffle. | Linux | Keep | Reject a stale track ID, disable seeking for live media and publish changed properties once. |
| KEY-04 | Report now-playing metadata and artwork | MPRIS supplies metadata with a private temporary cover when available. | Linux | Keep | Change track and station title. Confirm the preview changes and old files are removed at normal exit. |
| KEY-05 | Configure global hotkey actions | No application binding editor exists. | Missing | Next | Assign a custom binding, detect a collision, reassign it and remove it while playback is hidden. |
| KEY-06 | Enable or disable global bindings and default media keys independently | MPRIS and app-local shortcuts follow different paths. | Missing | Next | Test supported X11 and Wayland mechanisms, including declined permission. Preserve focused controls. |
| KEY-07 | Cycle focus between separate player windows | Window-manager focus and panel shortcuts exist. No full Ctrl+Tab cycle. | Partial | Later | Skip hidden surfaces, reach detached panels and return focus after closing a menu. |
| KEY-08 | Expose complete keyboard and accessible control names | Regular Qt controls have names. Some Classic controls are painted hit targets. | Partial | Later | Navigate transport, queue editing and EQ without a pointer and check accessible labels in two languages. |

## Preferences, startup and international text

Keep operating-system choices distinct from settings that can be handled entirely within this player. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| PREF-01 | Open Preferences and retain changes | Ctrl+P opens Settings. State is saved in the Linux profile. | Available | Keep | Preview a change, cancel, then save and restart. Verify the last accepted value only. |
| PREF-02 | Choose an interface language | Twelve bundled translations include English, Romanian and Arabic. | Linux | Keep | Change language while a dialog and detached panel are open. Check labels, shortcuts and saved language. |
| PREF-03 | Install and switch external WLZ language packs | Translation tables are shipped with the app. No WLZ loader exists. | Missing | Archive | If useful, assess a static text importer with explicit mapping and fallback for missing keys. |
| PREF-04 | Choose localized fonts and text direction | Qt handles Unicode and locale direction. Playlist-specific overrides are incomplete. | Partial | Later | Display mixed Arabic, Japanese and Latin titles. Keep physical left/right balance and frequency order consistent. |
| PREF-05 | Show a startup splash | There is no splash toggle. | Missing | Later | If added, keep it optional and avoid focus changes on background imports. |
| PREF-06 | Check for a newer version | The checkout updater checks upstream on demand. APT manages the system package. | Linux | Keep | Check from a clean checkout, then with local changes, and confirm neither check interrupts a running player. |
| PREF-07 | Check automatically at launch and select release candidates | There is no startup polling or RC setting. | Missing | Later | Design an opt-in check with a clear channel and an offline timeout. A disabled check makes no request. |
| PREF-08 | Report anonymous usage statistics | No usage-reporting preference or collection path is included. | Missing | Archive | Confirm ordinary offline playback has no dependency on a reporting service. |
| PREF-09 | Choose process priority | System scheduling is used. | Missing | Study | Measure responsiveness and audio continuity before exposing any process-level tuning. |
| PREF-10 | Set connection type, HTTP proxy and port-specific use | There is no explicit per-app proxy editor. | Missing | Later | Test a controlled proxy with and without authentication. Protect credentials from exported playlists and reports. |
| PREF-11 | View program help and build information | F1 opens shortcut and version details including Qt and display backend. | Available | Keep | Compare the running copy with --version and --status when both checkout and package exist. |

### Linux desktop acceptance

* **KDE Plasma**. Left-click the tray icon to hide and restore the player during playback on both X11 and Wayland. Check the visibility and zoom of each window. On native Wayland, KWin may change the positions of detached panels.
* **Xfce on X11**. Use Xfwm with composition on and off, a private Xfconf profile and the Status Tray. Exercise right-click menus, middle click, hide, restart the panel and terminate it. Verify playback and restored panels.
* **GNOME**. Check an indicator host with and without the optional click extension and with the menu binding unavailable. A missing host must leave a reachable player.
* **Wayland**. Test a native Qt surface without an X display, then XWayland. Check focus, menus, keyboard navigation and rejoining detached tools. Position assertions belong only to backends that expose global coordinates.
* **Desktop integration**. Use [test-mpris.sh](../../test-mpris.sh), [test-tray.py](../../test-tray.py) and [test-xfce.sh](../../test-xfce.sh). Record compositor, panel and distribution versions alongside any failure.
