# Components, plugins, installation and the llama

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

Winamp’s installer could assemble very different players. This page covers the shipped component families and the interfaces for optional add-ons. A plugin ecosystem has no finite list of every third-party behavior. Use a named component, version and fixture for each future compatibility claim.

Check the Linux side in [`install.sh`](../../install.sh), [`install_deps.py`](../../install_deps.py), [`launcher.py`](../../launcher.py), [`update.py`](../../update.py), [`packaging/build-deb.sh`](../../packaging/build-deb.sh), [`packaging/test-deb.sh`](../../packaging/test-deb.sh), [`desktop.py`](../../desktop.py).

## Plugin families and management

Treat Windows DLLs as historical interfaces. Current Linux playback uses GStreamer components installed on the system or supplied by the local build described in the README. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp release history](https://winampheritage.com/version-history).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| PLUGIN-01 | Run legacy Winamp 2 or 5 binary plugins | There is no Windows DLL host. | Missing | Archive | Document plugin dependencies and map desired functions to supported Linux components. |
| PLUGIN-02 | Use input decoders for additional media types | GStreamer probes content and selects appropriate plugins. | Linux | Keep | Test one present and one absent optional decoder. A missing plugin should not prevent unrelated playback. |
| PLUGIN-03 | Configure individual inputs, extensions and buffering | The installer checks capabilities. The player has no decoder configuration page. | Partial | Later | Show the component actually used and expose only supported options. Test reset and upgrade. |
| PLUGIN-04 | Select one output implementation and configure it | The system currently chooses a sink. | Partial | Next | See [audio output](sound.md). Keep a usable default and preserve mute when switching implementations. |
| PLUGIN-05 | Use the legacy Disk Writer output | Offline conversion is a separate command. | Missing | Archive | Document the difference between rendering an output stream and converting a source file. Do not silently capture playback. |
| PLUGIN-06 | Choose a DSP or effect module and bypass it | An EQ, balance and limiting chain exists. No extra effect host is available. | Missing | Study | Evaluate a native effect with explicit bypass and deterministic processing order. |
| PLUGIN-07 | Create Signal Processing Studio effect presets | No SPS editor or scripting runtime. | Missing | Study | Use a simple original effect to measure latency, bypass and level changes before studying compatibility. |
| PLUGIN-08 | Add general-purpose plugins | Desktop integrations are built into the application. | Missing | Study | Identify a narrow extension interface for one use case with explicit lifecycle and failure handling. |
| PLUGIN-09 | Extend the media library with additional views | Collections are defined in application code. | Missing | Study | Prototype a read-only view over a bounded result set. A failed view must leave playback and navigation intact. |
| PLUGIN-10 | Select a visualization module and control its lifecycle | Only the internal analyzer and scope exist. | Missing | Study | See the [visualization host](visuals.md). Start, configure and stop a renderer without a second player. |
| PLUGIN-11 | Show installed components, versions, configuration and About | Installation checks and F1 expose some runtime information. No component inspector exists. | Missing | Later | List relevant plugin names, versions, origin and capabilities with a copyable diagnostic summary. |
| PLUGIN-12 | Choose plugin folders and clear cached names | Discovery follows GStreamer rules and a version-checked local folder. | Missing | Later | Test runtime mismatch, missing directories and recovery after refreshing a cache. |
| PLUGIN-13 | Download and uninstall individual legacy extensions | No in-app Windows add-on catalog or installer. | Missing | Archive | Document package-managed alternatives. Never remove a shared system plugin from the player. |
| PLUGIN-14 | Configure Windows structured exception handling for plugins | No Windows plugin host is present. | Missing | Archive | Keep Windows-specific developer switches out of the Linux playback UI. |

## Install, configure and remove

The Windows setup flow included Full, Standard, Lite, Previous and Custom component selections. Linux has two supported installation paths with different update mechanisms. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.9.2 and 5.9.1 changes](https://www.techspot.com/downloads/3-winamp-full.html).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| INSTALL-01 | Choose an installation target | System Debian package or per-user launcher from a checkout. | Linux | Keep | Install each in isolation. Confirm the active path and which copy receives subsequent files. |
| INSTALL-02 | Choose features and dependencies | The installer probes capabilities and maps packages. There is no exact Windows edition selector. | Partial | Later | Identify required and optional dependencies, preview package changes and check missing-codec guidance. |
| INSTALL-03 | Create shortcuts and program menu entries | The application menu and command links are supported. | Linux | Keep | Check spaces in paths, preserved personal entries and switching back to the packaged command. |
| INSTALL-04 | Separate application data from per-user settings | Settings and playlists live under the user configuration directory. | Linux | Keep | Upgrade the package with nonempty state. Remove the app and confirm user data is preserved. |
| INSTALL-05 | Select language, initial skin and associations during setup | English and a desktop-derived theme are defaults. Skin and language can be changed later. | Partial | Later | Try first run offline. Offer optional setup without changing desktop defaults or overwriting saved choices. |
| INSTALL-06 | Install or upgrade without interactive setup screens | The package and checkout checks can run in a controlled environment. | Linux | Keep | Verify dependencies, desktop entries, clean upgrade, removal and recovery in a disposable root. |
| INSTALL-07 | Detect and report a wrong or old copy | --version, --status and F1 distinguish the launcher, running instance and package. | Linux | Keep | Run with a checkout ahead of the installed copy. Confirm the status command does not raise a hidden window. |
| INSTALL-08 | Recover settings and playlists after failure | An atomic state file, previous snapshot and checked large catalogs are used. | Linux | Keep | Simulate interrupted writes and a damaged snapshot. Recover a readable backup and preserve damaged data for inspection. |
| INSTALL-09 | Offer crash diagnostics | Tests and terminal logs are available. There is no interactive crash reporter. | Partial | Later | Prepare an opt-in local report without personal paths, track names, station tokens or raw configuration. |
| INSTALL-10 | Register or upgrade to a Pro license | LinuxWinamp has no product key or gated Pro edition. | Missing | Archive | Explain historical restrictions in the edition table. Keep current capabilities discoverable by feature. |

## Command line and automation interfaces

Use the [desktop commands](../../README.md#desktop-launcher) and [MPRIS controls](desktop.md) for existing Linux equivalents. These entries cover user-facing behavior rather than every numeric Windows API message. See [command-line example](https://superuser.com/questions/1773579/winamp-enqueue-folders-from-command-line/1773582) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| API-01 | Open files, directories and web locations from a command line | Positional arguments and second-instance forwarding work. | Linux | Keep | Pass a Unicode path, folder and local station URL. Verify order and quoting. |
| API-02 | Enqueue one invocation using /ADD | An enqueue preference exists. No one-shot CLI enqueue switch is exposed. | Partial | Next | Add an explicit Linux option and use it with a directory. The persistent preference and playing song must stay unchanged. |
| API-03 | Enumerate saved playlists from a command | The 5.8 notes mention /ENUMPLAYLISTS. The Linux command only imports by name from files. | Missing | Later | List saved names, entry counts and identifiers without opening a new UI or exposing private locations by default. |
| API-04 | Let other programs control the player | MPRIS and app-specific session bus calls replace several Windows automation workflows. | Linux | Keep | Exercise transport, track metadata, seek, volume, activate and quit through a private bus. |
| API-05 | Expose advanced playlist manipulation to integrations | There is no general Winamp IPC compatibility layer or full remote queue editor. | Missing | Study | Define explicit versioned operations and test duplicate identity plus rejection of stale mutations. |

## Later optional library services

Release-note entries need a version marker even where the providers are unavailable. See [5.9.2 and 5.9.1 changes](https://www.techspot.com/downloads/3-winamp-full.html).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| ERA-01 | Browse, import or download from the optional NFT Library module | No equivalent provider is integrated. | Missing | Archive | Record the optional module separately from local media. Offline use must never require a wallet or account. |
| ERA-02 | Start a media download from a library or playlist context menu | No general media downloader is included. | Missing | Later | For authorized direct media, reuse [transfer progress and cancellation](online.md). Keep streaming and saving distinct. |

## First-run demo, mascot and Easter egg

Mike was the llama associated with Winamp. Justin Frankel remembers a user emailing the team a line about Winamp whipping a llama’s ass. The joke stuck. Frankel later connected it to musician Wesley Willis. Radio presenter J.J. McKay voiced the short introduction many people remember from their first launch. See [Justin Frankel interview](https://bigthink.com/videos/big-think-interview-with-justin-frankel/) and [recording history](https://tedium.co/2017/11/20/wesley-willis-winamp-history/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| LLAMA-01 | Introduce the player with a short sample | LinuxWinamp includes its own 36-second demo, available on first launch and via Add → Demo. | Linux | Keep | Start with an empty profile, play the included demo offline and confirm it never replaces an existing user queue. |
| LLAMA-02 | Use Mike the llama as a recognizable mascot | LinuxWinamp uses its own lightning bolt identity. | Missing | Archive | Keep the historical reference in documentation and identify the correct application in menus and the tray. |
| LLAMA-03 | Reveal a hidden message in the title bar | Frankel recalls a title-bar Easter egg. LinuxWinamp has no matching hidden command. | Missing | Archive | Preserve the anecdote in the guide. Never depend on an undocumented gesture for a playback function. |

### Useful distinction

Installing a codec can enable another type of audio. Importing an EQF changes preset data. Opening a WSZ loads UI resources. Running a native plugin would execute code. Treat these as four separate operations in the interface, documentation and tests.
