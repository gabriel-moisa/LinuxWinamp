"""Shared freedesktop entry for system packages and per-user installations."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "0.13.0"
APP_TITLE = "LinxAmp"
PREVIEW = False
BUS_NAME = "org.mpris.MediaPlayer2.linxamp"
BUS_PATH = "/org/mpris/MediaPlayer2"
REMOTE = "org.linxamp.Player"
LEGACY_REMOTE = "org.linuxwinamp.Player"


def desktop_id():
    app_id = "io.github.gabriel_moisa.LinxAmp"
    return app_id if os.getenv("FLATPAK_ID") == app_id else "linxamp"


def legacy_bus_name():
    return "org.mpris.MediaPlayer2.linuxwinamp" + (".windows_preview" if PREVIEW else "")


MIME_TYPES = (
    "audio/mpeg",
    "audio/mp2",
    "audio/flac",
    "audio/ogg",
    "audio/opus",
    "audio/x-opus+ogg",
    "audio/x-flac+ogg",
    "audio/x-speex+ogg",
    "audio/x-wav",
    "audio/x-w64",
    "audio/x-voc",
    "audio/vnd.wave",
    "audio/x-wavpack",
    "audio/x-ape",
    "audio/x-aiff",
    "audio/basic",
    "audio/mp4",
    "audio/x-m4b",
    "audio/x-matroska",
    "audio/aac",
    "audio/ac3",
    "audio/x-ms-wma",
    "audio/x-mod",
    "audio/x-xm",
    "audio/x-s3m",
    "audio/x-it",
    "audio/x-vorbis+ogg",
    "audio/x-mpegurl",
    "application/x-mpegurl",
    "application/vnd.apple.mpegurl",
    "audio/x-scpls",
    "application/xspf+xml",
    "application/vnd.ms-wpl",
    "audio/x-ms-asx",
    "video/mp4",
    "video/webm",
    "video/x-matroska",
    "video/x-msvideo",
    "video/vnd.avi",
    "video/x-flv",
    "video/ogg",
    "video/x-theora+ogg",
    "video/quicktime",
    "video/x-ms-wmv",
    "application/vnd.ms-asf",
    "video/x-ms-asf",
    "video/mpeg",
    "video/mp2t",
)


def use_preview():
    """Select a separate player instance before importing any desktop or media code."""
    global APP_TITLE, BUS_NAME, PREVIEW
    if PREVIEW:
        return
    PREVIEW = True
    APP_TITLE = "LinxAmp Preview"
    BUS_NAME = "org.mpris.MediaPlayer2.linxamp.windows_preview"
    for variable, default in (
        ("XDG_CONFIG_HOME", ".config"),
        ("XDG_DATA_HOME", ".local/share"),
        ("XDG_CACHE_HOME", ".cache"),
        ("XDG_STATE_HOME", ".local/state"),
    ):
        base = Path(os.environ.get(variable, ""))
        if not base.is_absolute():
            base = Path.home() / default
        os.environ[variable] = str(base / "linxamp-windows-preview")


def menu_entry(data):
    return data / "applications/linxamp.desktop"


def running_build():
    # Address the current owner directly so diagnostics never start a player.
    try:
        import dbus
    except ImportError:
        return "D-Bus unavailable"
    try:
        bus = dbus.SessionBus()
        title, interface = APP_TITLE, REMOTE
        try:
            owner = bus.get_name_owner(BUS_NAME)
        except dbus.DBusException as error:
            if error.get_dbus_name() != "org.freedesktop.DBus.Error.NameHasNoOwner":
                raise
            owner = bus.get_name_owner(legacy_bus_name())
            title, interface = ("LinuxWinamp Preview" if PREVIEW else "LinuxWinamp"), LEGACY_REMOTE
        obj = bus.get_object(owner, BUS_PATH, introspect=False)
        version, script = dbus.Interface(obj, interface).GetBuild(timeout=1)
        return f"{title} {version} · {script}"
    except dbus.DBusException as error:
        name = error.get_dbus_name()
        if name == "org.freedesktop.DBus.Error.NameHasNoOwner":
            return "no player on this session bus"
        if name == "org.freedesktop.DBus.Error.UnknownMethod":
            return "player running · version unavailable on older builds"
        return "could not query the session bus or player"


def installation_status(source, data):
    from gnome_click import status

    print(f"Invoked    {APP_TITLE} {VERSION} · {source}")
    print("Running   ", running_build())
    if PREVIEW:
        print("Profile    ", Path(os.environ["XDG_CONFIG_HOME"]) / "linxamp")
        return
    if click := status():
        print("Tray click ", click)
    command_path = shutil.which("linxamp")
    print("Terminal  ", Path(command_path).resolve() if command_path else "not on PATH")
    local = Path.home() / ".local/bin/linxamp"
    if local.is_symlink() and not local.exists():
        print(f"Broken link  {local} -> {local.readlink()}")
        print("Reinstall the package or run ./install.sh --no-deps from the checkout.")
    dirs = os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    for folder in [data, *map(Path, dirs.split(":"))]:
        entry = menu_entry(folder)
        if folder.is_absolute() and entry.is_file():
            print("Menu      ", entry)
            content = entry.read_bytes()
            if matches_desktop_entry(content, "/usr/bin/linxamp"):
                print("Menu uses the system package.")
            elif matches_desktop_entry(content, str(source)):
                print("Menu uses this checkout, even when a system package is installed.")
            elif folder == data:
                print("A different local menu entry takes precedence over the system package.")
            break
    else:
        print("Menu       no desktop entry found")
    for label, query in (
        ("Debian", ["dpkg-query", "-W", "-f=${db:Status-Status} ${Version}"]),
        ("Pacman", ["pacman", "-Q"]),
        ("RPM", ["rpm", "-q"]),
    ):
        if shutil.which(query[0]):
            pkg = subprocess.run([*query, "linxamp"], capture_output=True, text=True, check=False)
            print(f"{label:<10}", pkg.stdout.strip() if pkg.returncode == 0 else "not installed")


def cli_info(option, script):
    if option in ("--enable-tray-click", "--disable-tray-click"):
        if PREVIEW:
            print("Use the regular player to configure GNOME tray integration.", file=sys.stderr)
            return 1
        from gnome_click import configure

        return configure(option == "--enable-tray-click")
    if option == "--status":
        installation_status(
            script, Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
        )
        return
    print(f"{APP_TITLE} {VERSION} · {script}")
    if option != "--version":
        print("""
Usage
  linxamp [FILE | FOLDER | URL | SKIN.wsz | SKIN.wal] ...
  linxamp --preview [FILE | FOLDER | URL | SKIN.wsz | SKIN.wal] ...  Use a separate preview profile
  linxamp --play FILE ...           Replace the queue and play
  linxamp --enqueue FILE ...        Append without starting playback
  linxamp --enqueue-play FILE ...   Append and start the first new item
  linxamp --insert FILE ...         Insert after the current track
  linxamp --import-playlist PLAYLIST ...
  linxamp --enable-tray-click    Enable single-click integration for GNOME AppIndicators
  linxamp --disable-tray-click   Restore GNOME's default tray behavior
  linxamp --status
  linxamp --backup-profile FILE | --restore-profile FILE
  linxamp --diagnostics
  linxamp --device --help
  linxamp --network --help
  linxamp --library-tools --help
  linxamp --direct-pcm hw:CARD,DEVICE FILE.wav (native hardware volume)
  linxamp --version
  linxamp --help

Import saves named playlists without replacing the queue.
Press F1 in the running player for its version and keyboard shortcuts.
""")


def matches_desktop_entry(content, executable):
    """Recognize our exact current and pre-0.4.4 entries during upgrades."""
    entry = desktop_entry(executable)
    if content in (entry.encode(), desktop_entry(executable, legacy=True).encode()):
        return True
    entry = (
        entry.replace("\nName=LinxAmp\n", "\nName=LinuxWinamp\n")
        .replace("\nIcon=linxamp-bolt\n", "\nIcon=linuxwinamp-bolt\n")
        .replace("\nStartupWMClass=linxamp\n", "\nStartupWMClass=linuxwinamp\n")
    )
    old_types = "MimeType=" + ";".join(MIME_TYPES) + ";\n"
    # Older launchers also repeated the application name in Keywords.
    for prefix in ("", "LinuxWinamp;"):
        previous = entry.replace("\nKeywords=", "\nKeywords=" + prefix)
        if content in (
            previous.encode(),
            previous.replace("\nKeywords=", "\n" + old_types + "Keywords=").encode(),
        ):
            return True
    return False


def desktop_entry(executable, *, legacy=False):
    # A MimeType line can make even an unselected launcher the automatic
    # fallback. Register types per user only from the opt-in dialog.
    if any(c in executable for c in "\n\r"):
        raise ValueError("Invalid launcher path")
    # Desktop files decode string escapes before splitting Exec into arguments.
    executable = "".join(("\\" if c in '\\"$`' else "") + c for c in executable)
    executable = executable.replace("\\", "\\\\").replace("%", "%%")
    return f"""[Desktop Entry]
Type=Application
Name=LinxAmp
GenericName=Media Player
GenericName[ro]=Player multimedia
Comment=Play music, videos and radio
Comment[ro]=Ascultă muzică, urmărește videoclipuri și redă posturi radio
Exec="{executable}" %U
Icon=linxamp-bolt
Terminal=false
StartupWMClass=linxamp
Categories=AudioVideo;Audio;Player;
Keywords=Music;Video;Radio;Playlist;Equalizer;
""" + ("NoDisplay=true\n" if legacy else "")


if __name__ == "__main__":
    print(desktop_entry(sys.argv[1]), end="")
