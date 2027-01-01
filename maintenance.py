"""Offline LinxAmp profile snapshots and multimedia diagnostics."""

import json
import os
import shutil
import stat
import tempfile
import zipfile
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

import profiles

LIMIT = 8 * 1024**3
MARKER = "LinxAmp-profile-v1"


def roots():
    paths = {key: profiles.directory(key).resolve() for key in profiles.ROOTS}
    a, b = paths.values()
    if a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError("Overlapping profile directories")
    return paths


def backup(target):
    paths = roots()
    if any(target.resolve().is_relative_to(root) for root in paths.values()):
        raise ValueError("Choose a destination outside the profile")
    total = 0
    with tempfile.NamedTemporaryFile(dir=target.parent) as tmp:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(MARKER, b"")
            for key, base in paths.items():
                if not base.exists():
                    continue
                for directory, folders, files in os.walk(base, onerror=raise_error):
                    for name in folders + files:
                        path = Path(directory) / name
                        if path.is_symlink() or not (path.is_dir() or path.is_file()):
                            raise ValueError(f"Unsupported profile entry: {path}")
                        if path.is_file():
                            total += path.stat().st_size
                        if total > LIMIT or len(archive.filelist) >= 100000:
                            raise ValueError("Profile too large")
                        archive.write(path, key + "/" + path.relative_to(base).as_posix())
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, target)


def raise_error(error):
    raise error


def restore(source):
    paths = roots()
    with ExitStack() as stack:
        stage = {}
        for key, base in paths.items():
            base.parent.mkdir(parents=True, exist_ok=True)
            folder = stack.enter_context(tempfile.TemporaryDirectory(dir=base.parent))
            stage[key] = Path(folder) / "new"
            stage[key].mkdir(mode=0o700)
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            if (
                MARKER not in archive.namelist()
                or len(entries) > 100000
                or sum(item.file_size for item in entries) > LIMIT
            ):
                raise ValueError("Invalid or oversized profile")
            for item in entries:
                if item.filename == MARKER:
                    continue
                path = Path(item.filename)
                if (
                    len(path.parts) < 2
                    or path.parts[0] not in paths
                    or ".." in path.parts
                    or stat.S_ISLNK(item.external_attr >> 16)
                ):
                    raise ValueError("Invalid path in profile")
                dest = stage[path.parts[0]].joinpath(*path.parts[1:])
                if item.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(item) as src, dest.open("xb") as out:
                        shutil.copyfileobj(src, out)
        from state import StateStore

        settings = stage["XDG_CONFIG_HOME"] / "state.json"
        StateStore(settings).unpack(json.loads(settings.read_text()))
        suffix = ".before-" + uuid4().hex
        replaced = []
        try:
            for key, base in paths.items():
                old = base.with_name(base.name + suffix) if base.exists() else None
                if old:
                    base.rename(old)
                replaced.append((key, base, old))
                stage[key].rename(base)
        except OSError:
            for key, base, old in reversed(replaced):
                if base.exists():
                    base.rename(stage[key])
                if old:
                    old.rename(base)
            raise
        return [old for _, _, old in replaced if old]


def diagnostics():
    from media import Gst

    for tool in ("ffmpeg", "ffprobe", "pactl", "fpcalc", "cdparanoia", "cdrdao", "flatpak"):
        print(tool, shutil.which(tool) or "missing")
    for group in (
        "mpg123audiodec avdec_mp3",
        "avdec_aac faad",
        "flacdec",
        "vorbisdec",
        "opusdec",
        "avdec_h264 openh264dec",
        "avdec_h265",
        "playbin",
        "pulsesink",
        "pipewiresink",
        "equalizer-nbands",
        "pitch",
        "freeverb",
        "cdparanoiasrc",
    ):
        print(group, next((f for f in group.split() if Gst.ElementFactory.find(f)), "missing"))


def run(args):
    import dbus

    import desktop
    import launcher

    if args == ["--diagnostics"]:
        diagnostics()
        return
    if len(args) != 2:
        raise ValueError("Usage: linxamp --backup-profile FILE | --restore-profile FILE")
    bus = dbus.SessionBus()
    if bus.name_has_owner(launcher.legacy_bus_name()) or bus.name_has_owner(desktop.NAME):
        raise ValueError("Close LinxAmp before managing profiles")
    owner = desktop.service.BusName(desktop.NAME, bus=bus, do_not_queue=True)
    try:
        path = Path(args[1]).expanduser()
        if args[0] == "--backup-profile":
            backup(path)
            print(path)
        else:
            for previous in restore(path):
                print("Previous profile:", previous)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ValueError(str(error)) from error
    finally:
        del owner
