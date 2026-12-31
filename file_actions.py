"""Opt-in, per-user file manager actions. Existing MIME choices stay untouched."""

import os
import shlex
import stat
from pathlib import Path

import launcher

ACTIONS = {
    "play": ("Play in LinxAmp", "Redă în LinxAmp"),
    "enqueue": ("Enqueue in LinxAmp", "Adaugă la coada LinxAmp"),
    "insert": ("Play next in LinxAmp", "Redă după piesa curentă în LinxAmp"),
    "enqueue-play": ("Enqueue and play in LinxAmp", "Adaugă și redă în LinxAmp"),
}


def files():
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    script = Path(__file__).resolve().with_name("linxamp.py")
    executable = "/usr/bin/linxamp" if script.parent == Path("/usr/share/linxamp") else str(script)
    command = next(
        line[5:-3]
        for line in launcher.desktop_entry(executable).splitlines()
        if line.startswith("Exec=")
    )
    dolphin = [
        "[Desktop Entry]",
        "Type=Service",
        "X-KDE-Submenu=LinxAmp",
        "MimeType=inode/directory;" + ";".join(launcher.MIME_TYPES) + ";",
        "Actions=" + ";".join(ACTIONS) + ";",
    ]
    result = {}
    for action, (label, ro) in ACTIONS.items():
        fields = [
            f"Name={label}",
            f"Name[ro]={ro}",
            "Icon=linxamp-bolt",
            f"Exec={command} --{action} -- %F",
        ]
        dolphin.extend(["", f"[Desktop Action {action}]", *fields])
        path = base / "Thunar/sendto" / f"linxamp-{action}.desktop"
        result[path] = "\n".join(["[Desktop Entry]", "Type=Application", *fields, ""])
        # Nautilus passes selected local files as separate positional arguments.
        result[base / "nautilus/scripts/LinxAmp" / label] = (
            f'#!/bin/sh\n[ "$#" -gt 0 ] || exit 0\nexec {shlex.quote(executable)} --{action} -- "$@"\n'
        )
    result[base / "kio/servicemenus/linxamp.desktop"] = "\n".join([*dolphin, ""])
    return result


def same(path, content):
    expected = content.encode()
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size != len(expected):
            return False
        with path.open("rb") as stream:
            return stream.read(len(expected) + 1) == expected
    except OSError:
        return False


def enabled():
    return all(same(path, content) for path, content in files().items())


def configure(enable):
    entries = files()
    if not enable:
        for path, content in entries.items():
            if same(path, content):
                path.unlink()
        return
    pending = []
    for path, content in entries.items():
        if path.is_symlink() or (path.exists() and not same(path, content)):
            raise FileExistsError(str(path))
    try:
        for path, content in entries.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("x", encoding="utf-8") as f:
                    pending.append(path)
                    f.write(content)
            path.chmod(stat.S_IRWXU)
    except OSError:
        for path in pending:
            path.unlink(missing_ok=True)
        raise
