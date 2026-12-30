# Classic windows, skins, Modern and Bento

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md) · [Window guide and verification steps](window-preview.md)

Winamp Classic is a set of fixed bitmap surfaces. Modern and Bento use a separate freeform skin system. LinuxWinamp has a regular Qt interface and a Classic renderer. A similar layout alone says nothing about whether a particular skin package can run.

**0.4.2 update** · [Modern Silver](../../README.md#modern-silver) uses the Classic docking engine and bundled [Winamp Modern++ artwork](../../modern_art/README.md). The [comparison guide](modern-silver.md) covers the player, drawers, WindowShade, visualizations and Library. The external Modern and Bento package formats remain unsupported.

**0.4.1 update** · [Manage skins](../../skin_manager.py) handles folder selection, previews, authors and managed copies. The [window guide](window-preview.md) covers Alt+W, clickable regions and compact panels. The comparison tables below describe the 0.2.0 baseline.

Check the Linux side in [`skin.py`](../../skin.py), [`skin_render.py`](../../skin_render.py), [`classic.py`](../../classic.py), [`classic_panels.py`](../../classic_panels.py), [`panel_layout.py`](../../panel_layout.py), [`linux_session.py`](../../linux_session.py), [`themes.py`](../../themes.py).

## Select and manage skins

Use a locally supplied archive. The [tested skins and instructions](../../README.md#winamp-classic-skins-and-windows) identify three reference cases. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Classic skin guide](https://winampskins.neocities.org/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| SKIN-01 | List and switch installed Classic skins | Skins lists local WSZ files in the application data directory. | Available | Keep | Switch between two skins and the regular UI during playback. Preserve the active decoder and row. |
| SKIN-02 | Load a skin directly | A file picker, drop and a local WSZ launch argument work. | Available | Keep | Try a valid file, a missing saved archive and a malformed ZIP. Recover a usable player. |
| SKIN-03 | Choose where skins are installed | The data directory is fixed by the Linux profile. Individual archives can be opened elsewhere. | Partial | Later | Choose a second folder, rescan without moving originals and handle a missing folder on restart. |
| SKIN-04 | Select a random skin on track changes | There is no random-skin mode. | Missing | Later | Choose from working local skins only. Exclude failures and keep playback running. |
| SKIN-05 | Show skin details and manage installed names | The menu lists filenames only. | Missing | Later | Display author and description as plain text where provided. Rename a managed copy without overwriting another file. |
| SKIN-06 | Uninstall a skin | There is no managed removal action. | Missing | Later | Return to a safe default before removing a managed copy. Never remove an externally opened archive implicitly. |
| SKIN-07 | Discover skins online | The README links to examples. There is no in-app catalog. | Partial | Later | Open a user-requested source externally and validate a local selection before switching. |
| SKIN-08 | Read older ZIP or unpacked Classic skins | The supported entry point is a WSZ archive. | Partial | Later | Detect a complete Classic layout before accepting an alternate container. Give a clear error for a Modern package. |

## Classic rendering and controls

Verify both pixel rendering and smooth scaling. Unrecognized artwork uses bitmap filtering. LinuxWinamp draws scalable approximations for three recognized Classic designs. See [Classic skin guide](https://winampskins.neocities.org/) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| CLASSIC-01 | Render the 275 × 116 main surface | The bitmap renderer uses the original control geometry. | Available | Keep | At native size test each transport button, status icon, slider and pressed state at its visual bounds. |
| CLASSIC-02 | Use the skin’s EQ and Playlist Editor sheets | The renderer draws both panels and optional EQ variants. | Available | Keep | Switch EQ layout, resize the editor and verify hit areas, selected row, fonts and scroll thumb. |
| CLASSIC-03 | Use a generic frame for auxiliary windows | The library and Thinger use LinuxWinamp controls within a generic frame. | Partial | Later | Verify a skin with and without the optional frame sheet. Long labels and controls remain accessible. |
| CLASSIC-04 | Apply regions for nonrectangular windows | Main and EQ region polygons are parsed. Other modes need comparison. | Partial | Next | Check holes, missing region data, narrow strips and hit tests inside and outside the shape. |
| CLASSIC-05 | Read playlist text colors and font | The reader parses PLEDIT.TXT with fallback colors. | Available | Keep | Choose a skin with different normal, active and selected colors. Check both row states and font fallback. |
| CLASSIC-06 | Apply a visualization palette | VISCOLOR.TXT is read with a fallback palette. | Available | Keep | Verify spectrum and waveform colors with a complete palette and an incomplete file. |
| CLASSIC-07 | Use skin glyphs in the title and time displays | Classic sprite glyphs and optional extended digits work. Full Unicode fidelity depends on the renderer. | Partial | Next | Compare long titles, diacritics, non-Latin text, negative remaining time and hour-long tracks. |
| CLASSIC-08 | Allow a system-font title and playlist font overrides | The editor uses the declared font. There is no complete override UI. | Partial | Later | Choose a Unicode font and increase text size without clipping selected rows. |
| CLASSIC-09 | Dim the inactive window title | No Classic preference for dimming inactive titles. | Missing | Later | Move focus among detached panels. Only the active one should use the focused artwork. |
| CLASSIC-10 | Use the small vertical shortcut bar | Five targets exist with different actions. The size toggle currently carries a Skins tooltip. | Partial | Next | Check every tooltip and action against the actual button. Add a visible or auto-hide preference. |
| CLASSIC-11 | Show tooltips or turn them off | Buttons and sliders have tooltips without a global switch. | Partial | Later | Disable hints without losing accessible names, keyboard navigation or gain readouts. |
| CLASSIC-12 | Use custom mouse cursors from a skin | Qt supplies platform cursors. | Missing | Later | If supported, load static cursor images with size limits. Use the desktop default when absent. |
| CLASSIC-13 | Choose Classic Playlist Editor button behavior | The five bottom controls open menus with fixed click handling. | Partial | Later | Verify single click, release, cancellation, keyboard menu and drag-out behavior. |
| CLASSIC-14 | Include the playlist position in the ticker | The Classic title includes position when a queue exists. | Partial | Later | Hide and restore only the position, preserving duration and scrolling. |

## Window management

On native Wayland, a compositor decides placement. Test proximity snapping on X11 or XWayland and direct drop on native Wayland. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| WIN-01 | Move connected windows together | The main title moves attached panels. | Available | Keep | Build a vertical stack and a side layout. Drag each main title without changing relative positions. |
| WIN-02 | Detach, dock and snap at edges | A dragged panel can join another panel or a group. Shift bypasses snapping. | Available | Keep | Test left, right, top, bottom and a seam spanning two panels. Repeat while playing. |
| WIN-03 | Change the docking distance | The X11 proximity threshold is 18 logical pixels. | Partial | Later | Expose a distance control and test inside, outside and disabled snapping at two scale factors. |
| WIN-04 | Resize the playlist and library smoothly | Panel sizes, edges, corners and reset gestures are supported. | Available | Keep | Drag diagonally and confirm geometry, row count and scroll position stay valid. |
| WIN-05 | Use Windowshade on the player and tools | Ctrl+W and double-click collapse or expand panels. | Available | Keep | Check main, EQ and editor separately, including a detached panel after restart. |
| WIN-06 | Use double size | The Classic size toggle switches between 100% and 200% subject to available space. More sizes are in Scale. | Available | Keep | Verify an exact 2× setting on a large screen and safe fitting on a smaller one. |
| WIN-07 | Choose whether double size also affects the EQ | Scale applies to the group with independent module sizes. | Partial | Later | Change the main size with linked EQ on and off, then restore a named layout. |
| WIN-08 | Keep the player above other windows | No application-level always-on-top preference. | Missing | Next | Check both attached and detached windows. Show when the compositor declines the request. |
| WIN-09 | Drag the player from unused surface space with EasyMove | The documented method is dragging the title bar. | Missing | Later | Toggle free dragging on blank areas and verify sliders, buttons and text clicks keep their normal behavior. |
| WIN-10 | Show or hide the main window independently | Tray visibility acts on the group. Individual tool visibility is configurable. | Partial | Later | Hide the main surface, keep the editor reachable and provide a reliable way back. |
| WIN-11 | Restore window geometry and visibility | Named layouts, remembered positions where supported and screen fitting are available. | Linux | Keep | Save and reload a multi-panel layout after removing a monitor. Keep one usable restore path. |
| WIN-12 | Minimize and restore | Alt+M and title controls use Qt and the desktop. | Linux | Keep | Minimize while a dialog is open, restore the right window and verify playback continues. |
| WIN-13 | Use LiteStep-specific virtual desktop behavior | LiteStep’s Windows shell integration is absent. | Missing | Archive | Document relevant workspace or window-manager rules for Linux if requested. |

## Modern, freeform and Bento

Bento is a skin and workflow built on the Modern stack. The [5.9.1 and 5.9.2 notes](https://www.techspot.com/downloads/3-winamp-full.html) also mention Big Bento and docked toolbar persistence. See [Modern skin guide](https://winamp.spacecatsamba.com/resources/modern-skinning-tutorial/) and [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| MODERN-01 | Load a WAL package and XML-defined layout | The WSZ reader accepts Classic bitmaps only. | Missing | Study | Inventory resources and parse a tiny user-supplied static layout. Reject unsupported features before activation. |
| MODERN-02 | Render freeform layers, groups, masks and states | No Modern object renderer. | Missing | Study | Test a synthetic layout with transparent layers, pressed controls and a resizable group at two scales. |
| MODERN-03 | Use MAKI scripting for dynamic skin behavior | No script engine is present. | Missing | Study | Separate script-dependent skins from static ones. State the supported behavior without running untrusted skin code. |
| MODERN-04 | Integrate all player modules in a Bento-style shell | The normal interface combines transport and collections. EQ and video are separate. Browser modules are absent. | Partial | Study | Prototype docking a shared player, library and editor without duplicating playback or global shortcuts. |
| MODERN-05 | Change skin color themes | Five supplied palettes, custom colors and original colors work. Modern color sets are unsupported. | Partial | Next | Save, cancel and delete a theme, restore the skin palette and compare menus and detached panels. |
| MODERN-06 | Dock a toolbar to the screen edge | No desktop toolbar mode. | Missing | Later | Test workspace reservation, auto-hide, keyboard access and restoration after a monitor disconnect. |
| MODERN-07 | Link scale across windows or remember individual and shaded scales | Classic group scaling and layout presets cover some behavior. | Partial | Later | Change shade scale independently and verify normal scale survives a restart. |
| MODERN-08 | Link opacity across modules and compact states | Transparency is global with an opaque fallback without compositing. | Partial | Later | Preview, cancel and persist. Compare normal and shaded surfaces with compositing on and off. |
| MODERN-09 | Fade to opaque when hovered or focused | No automatic opacity transition. | Missing | Later | Exercise fade-in, hold, fade-out and a keyboard-focused menu without flicker. |
| MODERN-10 | Tune animation timer, ticker speed and pixel step | The ticker uses built-in timing. | Missing | Later | Check smooth movement on long Unicode titles and reduced work when hidden. |
| MODERN-11 | Map fonts per skin, Unicode range or component | Font choice uses Qt and the Classic font setting. | Missing | Later | Test fallback for Arabic, Japanese and mixed Latin text without breaking right-to-left input. |

### Compatibility boundary

Treat archive parsing, window placement and visual similarity as independent questions. A skin that loads can still have a misaligned button or wrong title state. Compare interactive controls in normal, compact, detached and restored layouts using real input. A complete Modern runtime is a separate project. A first milestone can list required features and give a useful explanation for unsupported packages.
