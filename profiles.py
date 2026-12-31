"""Find and upgrade per-user profiles, independently of desktop file associations."""

import fcntl
import os
from pathlib import Path

import launcher

ROOTS = {
    "XDG_CONFIG_HOME": ".config",
    "XDG_DATA_HOME": ".local/share",
}
PREVIEW = "linxamp-windows-preview"
OLD_PREVIEW = "linuxwinamp-windows-preview"


def root(variable):
    base = Path(os.getenv(variable, ""))
    return base if base.is_absolute() else Path.home() / ROOTS[variable]


def _existing(base, names):
    return next((base / name for name in names if (base / name).is_dir()), None)


def directory(variable):
    """Also work before migration, under read-only homes and with a running old player."""
    base = root(variable)
    if launcher.PREVIEW and base.name == PREVIEW and not base.exists():
        base = _existing(base.parent, (OLD_PREVIEW,)) or base
    return _existing(base, ("linxamp", "linuxwinamp", "unda")) or base / "linxamp"


def _move(base, name, previous):
    if not base.is_dir():
        return
    target = base / name
    # Serialize a first launch and a concurrent playlist import. Don't replace
    # a pre-existing directory, file, or dangling symlink, even if it is empty.
    fd = os.open(base, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if target.exists() or target.is_symlink():
            return
        old = _existing(base, previous)
        if not old:
            return
        if old.is_symlink():
            target.symlink_to(old.name)
        else:
            old.rename(target)
            try:
                # Preserve absolute paths in saved skins, playlists and shortcuts.
                old.symlink_to(name)
            except OSError:
                if not old.exists() and not old.is_symlink():
                    target.rename(old)
                raise
    finally:
        os.close(fd)


def migrate():
    """Called only for the owning player or an offline playlist import."""
    for variable in ROOTS:
        base = root(variable)
        try:
            if launcher.PREVIEW and base.name == PREVIEW:
                _move(base.parent, PREVIEW, (OLD_PREVIEW,))
            _move(base, "linxamp", ("linuxwinamp", "unda"))
        except OSError:
            # Access through the previous name remains possible on read-only
            # or non-POSIX filesystems without support for renames or symlinks.
            continue


def remap_skins(settings):
    """Match saved imports to the new listing only when both paths refer to the same folder."""
    current = root("XDG_DATA_HOME") / "linxamp/skins"
    if not current.is_dir():
        return
    base = current.parent.parent
    bases = [base]
    if launcher.PREVIEW and base.name == PREVIEW:
        bases.append(base.parent / OLD_PREVIEW)
    for folder in bases:
        for old in ("linuxwinamp", "unda"):
            before = folder / old / "skins"
            try:
                if not before.samefile(current):
                    continue
            except OSError:
                continue
            if settings["skin_folder"] == str(before):
                settings["skin_folder"] = str(current)
            skin = Path(settings["skin"])
            if skin.parent == before:
                settings["skin"] = str(current / skin.name)
            copies = settings["skin_copies"]
            for key in list(copies):
                path = Path(key)
                if path.parent == before:
                    copies.setdefault(str(current / path.name), copies.pop(key))
