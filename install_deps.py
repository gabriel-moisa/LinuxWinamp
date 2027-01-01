"""Probe the system Python, Qt and GStreamer before installing the launcher."""

import argparse
import ctypes
import os
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from launcher import desktop_entry, installation_status, matches_desktop_entry, menu_entry
from linux_session import desktop_name, platforms

# Capability -> package(s). Use distro repositories, never mix Qt major
# versions or replace the display server, compositor or audio server.
PACKAGES = {
    # APT, DNF, Pacman, Zypper. On Tumbleweed use the python3-* provides
    # for the distribution interpreter, even across Python minor upgrades.
    "qt": ("python3-pyqt6", "python3-pyqt6", "python-pyqt6", "python3-PyQt6"),
    "svg": (
        "python3-pyqt6.qtsvg",
        "python3-pyqt6 qt6-qtsvg",
        "python-pyqt6 qt6-svg",
        "python3-PyQt6 libQt6Svg6",
    ),
    "svg-icons": ("qt6-svg-plugins", "qt6-qtsvg", "qt6-svg", "libQt6Svg6"),
    "xcb": ("qt6-qpa-plugins", "qt6-qtbase-gui", "qt6-base", "libQt6Gui6"),
    "keysyms": ("libxcb-keysyms1", "xcb-util-keysyms", "xcb-util-keysyms", "libxcb-keysyms1"),
    "cursor": ("libxcb-cursor0", "xcb-util-cursor", "xcb-util-cursor", "libxcb-cursor0"),
    "wayland": ("qt6-wayland", "qt6-qtwayland", "qt6-base qt6-wayland", "libQt6Gui6 qt6-wayland"),
    "gi": ("python3-gi", "python3-gobject", "python-gobject", "python3-gobject"),
    "gst": ("gir1.2-gstreamer-1.0", "gstreamer1", "gstreamer", "typelib-1_0-Gst-1_0"),
    "dbus": ("python3-dbus", "python3-dbus", "python-dbus", "python3-dbus-python"),
    "mutagen": ("python3-mutagen", "python3-mutagen", "python-mutagen", "python3-mutagen"),
    "subtitles": (
        "gstreamer1.0-x",
        "gstreamer1-plugins-base",
        "gst-plugins-base",
        "gstreamer-plugins-base",
    ),
    "base": (
        "gstreamer1.0-plugins-base",
        "gstreamer1-plugins-base",
        "gst-plugins-base",
        "gstreamer-plugins-base",
    ),
    "good": (
        "gstreamer1.0-plugins-good",
        "gstreamer1-plugins-good",
        "gst-plugins-good",
        "gstreamer-plugins-good",
    ),
    "bad": (
        "gstreamer1.0-plugins-bad",
        "gstreamer1-plugins-bad-free",
        "gst-plugins-bad",
        "gstreamer-plugins-bad",
    ),
    "ugly": (
        "gstreamer1.0-plugins-ugly",
        "gstreamer1-plugins-ugly-free",
        "gst-plugins-ugly",
        "gstreamer-plugins-ugly",
    ),
    "libav": (
        "gstreamer1.0-libav",
        "gstreamer1-plugin-libav",
        "gst-libav",
        "gstreamer-plugins-libav",
    ),
    "pipewire": (
        "gstreamer1.0-pipewire",
        "pipewire-gstreamer",
        "gst-plugin-pipewire",
        "gstreamer-plugin-pipewire",
    ),
    "alsa": (
        "gstreamer1.0-alsa",
        "gstreamer1-plugins-base",
        "gst-plugins-base",
        "gstreamer-plugins-base",
    ),
    "ffmpeg": ("ffmpeg", "ffmpeg-free", "ffmpeg", "ffmpeg"),
    "launcher": ("desktop-file-utils",) * 4,
    "xfconf": ("xfconf",) * 4,
    "indicator": (
        "gir1.2-dbusmenu-glib-0.4",
        "libdbusmenu",
        "libdbusmenu-glib",
        "typelib-1_0-Dbusmenu-0_4",
    ),
}
TOOLS = ("apt-get", "dnf", "pacman", "zypper")
PLUGINS = {
    "subtitles": "textoverlay",
    "base": "playbin appsink audioconvert audioresample",
    "good": "autoaudiosink souphttpsrc audioamplify equalizer-nbands audiopanorama audiodynamic spectrum",
    "libav": "avdec_mpeg4",
    "bad": "tsdemux mpegpsdemux openmptdec",
    "ugly": "asfdemux",
}
EXTRAS = {"indicator", "xfconf", "bad", "ugly", "libav"}


def manager(release):
    # ID_LIKE lists compatible distributions, not necessarily in a fixed order.
    distro = release.get("ID", "").lower()
    variant = release.get("VARIANT_ID", "").lower()
    # A matching base distribution does not make an immutable host writable.
    if distro in {"steamos", "bazzite", "opensuse-microos", "opensuse-aeon", "opensuse-kalpa"}:
        return None
    if variant in {"silverblue", "kinoite", "sericea", "onyx", "coreos"}:
        return None
    for name in (distro, *release.get("ID_LIKE", "").lower().split()):
        if name in ("ubuntu", "debian", "linuxmint", "pop", "xubuntu", "zorin", "neon"):
            return "apt-get"
        if name == "fedora":
            return "dnf"
        if name in ("cachyos", "arch", "manjaro", "endeavouros", "garuda"):
            return "pacman"
        if name == "opensuse-tumbleweed":
            return "zypper"
    return None


def apt_svg_plugins():
    # Older Debian and Ubuntu releases ship the plugins in libqt6svg6.
    try:
        info = subprocess.run(
            ["apt-cache", "show", "--no-all-versions", "qt6-svg-plugins"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=8,
            check=False,
        )
        return b"Package: qt6-svg-plugins\n" in info.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def command(tool, missing):
    if not tool or not missing:
        return []
    packages = {pkg for key in missing for pkg in PACKAGES[key][TOOLS.index(tool)].split()}
    if tool == "apt-get" and "svg-icons" in missing and not apt_svg_plugins():
        packages.discard("qt6-svg-plugins")
        packages.add("libqt6svg6")
    options = {
        "apt-get": ["install", "--no-remove", "--no-install-recommends"],
        "dnf": ["install"],
        "pacman": ["-S", "--needed"],
        "zypper": ["install", "--no-recommends"],
    }
    return [tool, *options[tool], *sorted(packages)]


def has_module(name):
    try:
        if name == "gi.repository.Dbusmenu":
            import gi

            gi.require_version("Dbusmenu", "0.4")
        __import__(name)
        return True
    except (ImportError, ValueError, OSError):
        return False


def qt_probe(missing, requested):
    version = None
    directory = None
    try:
        from PyQt6 import QtWidgets  # noqa: F401
        from PyQt6.QtCore import QLibraryInfo, qVersion

        version = qVersion()
        directory = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / "platforms"
    except (ImportError, OSError):
        missing.add("qt")
    if "xcb" in requested:
        try:
            ctypes.CDLL("libxcb-keysyms.so.1")
        except OSError:
            missing.add("keysyms")
    if not version and "xcb" in requested:
        # Newer Qt xcb plugins need libxcb-cursor even without recommends.
        missing.add("cursor")
    if not has_module("PyQt6.QtSvg"):
        missing.add("svg")
    if not directory or not all(
        (directory.parent / plugin).is_file()
        for plugin in ("imageformats/libqsvg.so", "iconengines/libqsvgicon.so")
    ):
        missing.add("svg-icons")
    for backend in requested:
        if backend not in ("wayland", "xcb"):
            continue
        candidates = sorted(directory.glob("libq" + backend + "*.so")) if directory else []
        for path in candidates:
            try:
                ctypes.CDLL(str(path))
                break
            except OSError as error:
                if "libxcb-cursor" in str(error):
                    missing.add("cursor")
        else:
            missing.add(backend)
    return version


def gst_probe(missing):
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    pipewire = runtime and (Path(runtime) / "pipewire-0").is_socket()
    if not has_module("gi.repository.Gio"):
        missing.add("gi")
    if not has_module("mutagen"):
        vendor = Path(__file__).resolve().parent / "vendor/usr/lib/python3/dist-packages"
        if not (vendor / "mutagen/__init__.py").is_file():
            missing.add("mutagen")
    try:
        if not missing.intersection(("qt", "gi", "mutagen")):
            # Include compatible codecs prepared locally for this checkout.
            from media import Gst
        else:
            import gi

            gi.require_version("Gst", "1.0")
            from gi.repository import Gst

            Gst.init(None)
    except (ImportError, ValueError, OSError):
        missing.update(("gst", "pipewire" if pipewire else "alsa", *PLUGINS))
        return None
    for key, elements in PLUGINS.items():
        absent = [name for name in elements.split() if not Gst.ElementFactory.find(name)]
        if absent:
            print("GStreamer missing:", ", ".join(absent))
            missing.add(key)
    if Gst.version()[:2] < (1, 28) and not Gst.ElementFactory.find("hlsdemux"):
        missing.add("bad")
    if pipewire:
        if not Gst.ElementFactory.find("pipewiresink"):
            missing.add("pipewire")
    elif not any(Gst.ElementFactory.find(f"{sink}sink") for sink in ("pulse", "pipewire", "alsa")):
        missing.add("alsa")
    return ".".join(map(str, Gst.version()[:3]))


def inspect():
    desktop = desktop_name()
    requested = platforms(os.environ)
    # From a text console prepare both backends. Qt decides at launch.
    backends = requested or ("xcb", "wayland")
    missing = set()
    qt = qt_probe(missing, backends)
    gst = gst_probe(missing)
    if not has_module("dbus.mainloop.glib"):
        missing.add("dbus")
    if desktop == "gnome" and not has_module("gi.repository.Dbusmenu"):
        missing.add("indicator")
    if desktop == "xfce" and not shutil.which("xfconf-query"):
        missing.add("xfconf")
    if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
        missing.add("ffmpeg")
    if not all(shutil.which(x) for x in ("desktop-file-validate", "update-desktop-database")):
        missing.add("launcher")
    print(f"LinxAmp · {desktop} · {'/'.join(backends)} · Qt {qt or '—'} · GStreamer {gst or '—'}")
    if qt and tuple(map(int, qt.split(".")[:2])) < (6, 4):
        raise SystemExit("LinxAmp requires Qt 6.4 or newer.")
    if missing:
        print("Missing capabilities:", ", ".join(sorted(missing)))
    return missing


def check_menu(entry, source, previous=None):
    if entry.is_symlink() or (entry.exists() and not entry.is_file()):
        raise SystemExit(f"Preserving a linked or non-regular desktop entry at {entry}")
    if not entry.exists():
        return
    content = entry.read_bytes()
    if any(matches_desktop_entry(content, str(script)) for script in _scripts(source)):
        return
    # Moving a checkout leaves both the old command link and its exact menu
    # entry. Allow relocation only when the two agree and the old path is gone.
    if _moved(previous) and matches_desktop_entry(content, str(previous)):
        return
    raise SystemExit(f"Preserving a custom desktop entry or another checkout at {entry}")


def _scripts(source):
    return source, source.with_name("linuxwinamp.py")


def _moved(target):
    return (
        target is not None
        and target.is_absolute()
        and target.name in ("linxamp.py", "linuxwinamp.py")
        and not target.exists()
    )


def _target(path):
    return path.readlink() if path.is_symlink() else None


def _launchers(source, data, bin_dir, prefix=Path("/usr")):
    """Preflight both generations before replacing any per-user shortcut."""
    canonical = menu_entry(data)
    legacy = canonical.with_name("linuxwinamp.desktop")
    managed = {*_scripts(source), prefix / "bin/linxamp", prefix / "bin/linuxwinamp"}
    for entry in (canonical, legacy):
        previous = _target(bin_dir / entry.stem)
        check_menu(entry, source, previous)
        if (
            _moved(previous)
            and entry.exists()
            and matches_desktop_entry(entry.read_bytes(), str(previous))
        ):
            managed.add(previous)
    links = []
    for name in ("linxamp", "linuxwinamp", "lw", "unda"):
        path = bin_dir / name
        target = _target(path)
        if (
            target in managed
            or (name == "unda" and target == source.with_name("unda.py"))
            or (target is None and not path.exists())
        ):
            links.append(path)
        elif name == "linxamp":
            raise SystemExit(f"Preserving unrelated command at {path}")
    return canonical, legacy, links


def _link_commands(paths, target):
    if paths:
        with TemporaryDirectory(dir=paths[0].parent) as temp:
            for path in paths:
                (Path(temp) / path.name).symlink_to(target)
            for path in paths:
                (Path(temp) / path.name).replace(path)


def _refresh(directory):
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(directory)], check=True)


def _missing_icons(data):
    directory = data / "icons/hicolor/scalable/apps"
    for name in ("linxamp.svg", "linxamp-bolt.svg"):
        icon = directory / name
        if not icon.is_symlink() and not icon.exists():
            yield icon


def _install_icons(source, data):
    for icon in _missing_icons(data):
        icon.parent.mkdir(parents=True, exist_ok=True)
        svg = source.with_suffix(".svg").read_bytes()
        with icon.open("xb") as target:
            target.write(svg)
    _refresh_icons(data)


def _refresh_icons(data):
    theme = data / "icons/hicolor"
    # GTK checks the theme root's timestamp, not the nested apps directory.
    os.utime(theme, None)
    if (theme / "icon-theme.cache").is_file() and shutil.which("gtk-update-icon-cache"):
        subprocess.run(["gtk-update-icon-cache", "-qft", str(theme)], check=False)
    # Plasma can keep a missing icon cached even after the SVG is installed.
    if (
        desktop_name() == "kde"
        and os.getenv("DBUS_SESSION_BUS_ADDRESS")
        and shutil.which("dbus-send")
    ):
        subprocess.run(
            [
                "dbus-send",
                "--session",
                "--type=signal",
                "/KIconLoader",
                "org.kde.KIconLoader.iconChanged",
                "int32:0",
            ],
            check=False,
        )


def register(source, data, bin_dir):
    """Publish validated launchers without touching the user's MIME preferences."""
    canonical, legacy, links = _launchers(source, data, bin_dir)
    for folder in (canonical.parent, bin_dir):
        folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=canonical.parent) as temp:
        for entry in (canonical, legacy):
            stage = Path(temp) / entry.name
            stage.write_text(desktop_entry(str(source), legacy=entry == legacy), encoding="utf-8")
            stage.chmod(0o644)
            subprocess.run(["desktop-file-validate", stage], check=True)
        _install_icons(source, data)
        if not os.access(source, os.X_OK):
            source.chmod(source.stat().st_mode | 0o111)
        _link_commands(links, source)
        for entry in (canonical, legacy):
            (Path(temp) / entry.name).replace(entry)
    _refresh(canonical.parent)


def upgrade_launchers():
    """Repair managed shortcuts and stale icon caches after a source update."""
    source = Path(__file__).resolve().with_name("linxamp.py")
    old = source.with_name("linuxwinamp.py")
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    bin_dir = Path.home() / ".local/bin"
    entry = menu_entry(data)
    legacy = entry.with_name("linuxwinamp.desktop")
    try:
        if (
            not entry.exists()
            and not entry.is_symlink()
            and _target(bin_dir / "linuxwinamp") == old
            and not legacy.is_symlink()
            and legacy.is_file()
            and matches_desktop_entry(legacy.read_bytes(), str(old))
        ):
            register(source, data, bin_dir)
        elif entry.is_file() and not entry.is_symlink():
            theme = data / "icons/hicolor"
            cache = theme / "icon-theme.cache"
            icon = theme / "scalable/apps/linxamp-bolt.svg"
            stale = (
                cache.is_file()
                and icon.is_file()
                and max(cache.stat().st_mtime_ns, theme.stat().st_mtime_ns)
                < icon.stat().st_mtime_ns
            )
            if stale or any(_missing_icons(data)):
                if matches_desktop_entry(entry.read_bytes(), str(source)):
                    _install_icons(source, data)
    except (OSError, SystemExit, subprocess.CalledProcessError):
        # A custom shortcut or read-only desktop must not prevent playback.
        return


def use_system(source, data, bin_dir, prefix=Path("/usr")):
    """Retire only shortcuts that this checkout can identify as its own."""
    program = prefix / "bin/linxamp"
    system_entry = menu_entry(prefix / "share")
    if not (program.is_file() and os.access(program, os.X_OK) and system_entry.is_file()):
        raise SystemExit("Install the LinxAmp system package first.")
    canonical, legacy, links = _launchers(source, data, bin_dir, prefix)
    # Keep shell aliases and cached executable paths usable. The system
    # desktop entries follow package updates, including the old MIME ID.
    _link_commands([path for path in links if path.is_symlink()], program)
    if canonical.exists() or legacy.exists():
        canonical.unlink(missing_ok=True)
        legacy.unlink(missing_ok=True)
        _refresh(canonical.parent)
    print(f"System launcher selected · {program}")
    print("Quit LinxAmp before relaunching. The running player is unchanged.")


def main():
    parser = argparse.ArgumentParser(prog="./install.sh", allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--check", action="store_true", help="verify dependencies without changing the installation"
    )
    group.add_argument("--check-core", action="store_true", help="check required dependencies only")
    group.add_argument(
        "--dry-run", action="store_true", help="print the package plan without installing"
    )
    group.add_argument(
        "--no-deps",
        action="store_true",
        help="register the player without invoking a package manager",
    )
    group.add_argument("--status", action="store_true", help="show launchers and package version")
    group.add_argument(
        "--use-system",
        action="store_true",
        help="switch this checkout's launchers to the installed system package",
    )
    args = parser.parse_args()
    source = Path(__file__).resolve().with_name("linxamp.py")
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    if args.status or args.use_system:
        if args.status:
            installation_status(source, data)
        else:
            use_system(source, data, Path.home() / ".local/bin")
        return 0
    if sys.version_info < (3, 11):  # noqa: UP036 - setup runs on older interpreters too
        raise SystemExit("LinxAmp requires Python 3.11 or newer. Use the distribution Python.")
    install = not (args.check or args.check_core or args.dry_run)
    bin_dir = Path.home() / ".local/bin"
    if install:
        _launchers(source, data, bin_dir)
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    print(release.get("PRETTY_NAME", "Linux"), platform.machine())
    tool = None if Path("/run/ostree-booted").exists() else manager(release)
    missing = inspect()
    cmd = command(tool, missing)
    if cmd:
        print("Packages:", shlex.join(cmd), flush=True)
    elif missing:
        print(
            "No automatic package installation on this system. Prepare dependencies with "
            "your distribution's tools, then run ./install.sh --no-deps."
        )
    if args.dry_run:
        return 0
    if (
        missing
        and not (args.check or args.check_core or args.no_deps)
        and cmd
        and shutil.which(tool)
    ):
        if os.geteuid() != 0:
            if not shutil.which("sudo") or not sys.stdin.isatty():
                raise SystemExit(
                    "Run the package command above as administrator, then repeat ./install.sh."
                )
            cmd.insert(0, "sudo")
        result = subprocess.run(cmd, check=False)
        if result.returncode:
            return result.returncode
        # Re-import with the newly installed native libraries in a fresh process.
        return subprocess.call([sys.executable, __file__, "--no-deps"])
    if missing - EXTRAS or (args.check and missing):
        return 1
    if missing:
        print("Optional codecs or desktop integration are unavailable.")
    else:
        print("Runtime checks passed.")
    if install:
        register(source, data, bin_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
