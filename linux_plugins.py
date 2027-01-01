"""One-shot, explicitly enabled Linux executables speaking LinxAmp JSON API v1."""

import json
import os
import stat
from pathlib import Path

from PyQt6.QtCore import QProcess, QProcessEnvironment, QTimer

LIMIT = 16384


def plugins():
    value = os.getenv("LINXAMP_PLUGIN_DIR")
    if not value:
        return
    root = Path(value)
    if not root.is_absolute():
        return
    try:
        info = root.lstat()
        if info.st_uid != os.getuid() or info.st_mode & 0o022 or not stat.S_ISDIR(info.st_mode):
            return
        for path in sorted(root.glob("*.linxamp-plugin")):
            info = path.lstat()
            if (
                stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid()
                and not info.st_mode & 0o022
                and os.access(path, os.X_OK)
                and path.stem.isprintable()
            ):
                yield path
    except OSError:
        return


def menu(w, parent):
    paths = list(plugins())
    if not paths:
        return
    group = parent.addMenu("LinxAmp · API 1")
    for path in paths:
        group.addAction(path.stem.replace("&", "&&"), lambda checked=False, p=path: launch(w, p))


def respond(w, raw):
    if len(raw) > LIMIT:
        raise ValueError("Oversized response")
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("api") != 1:
        raise ValueError("Invalid response")
    action = data.get("action")
    value = data.get("value")
    if action == "notice" and isinstance(value, str) and value.isprintable() and len(value) <= 256:
        w.show_notice(value)
    elif action == "volume" and type(value) is int and 0 <= value <= 100:
        w.set_volume(value)
    elif action == "seek" and type(value) in (float, int) and 0 <= value <= w.engine.duration:
        w.engine.seek(value)
    elif action == "next":
        w.step(1, keep=True)
    elif action == "pause":
        w.engine.set_state("Paused")
    else:
        raise ValueError("Invalid action")


def launch(w, path):
    if path not in plugins() or getattr(w, "active_plugin", None):
        return
    info = w.now_info()
    payload = {
        "api": 1,
        "state": w.engine.state,
        "position": w.engine.position,
        "duration": w.engine.duration,
        "volume": w.s["volume"],
        "track": {k: str(info.get(k, ""))[:512] for k in ("title", "artist", "album", "genre")},
    }
    serial = w.serial
    proc = w.active_plugin = QProcess(w)
    env = QProcessEnvironment()
    for key in ("HOME", "USER", "LANG", "LC_ALL"):
        if key in os.environ:
            env.insert(key, os.environ[key])
    env.insert("PATH", "/usr/local/bin:/usr/bin:/bin")
    proc.setProcessEnvironment(env)
    proc.setStandardErrorFile(QProcess.nullDevice())
    timer = QTimer(proc)
    timer.setSingleShot(True)
    output = bytearray()

    def read():
        output.extend(bytes(proc.readAllStandardOutput()))
        if len(output) > LIMIT:
            proc.kill()

    def finish(*args):
        if w.active_plugin is not proc:
            return
        timer.stop()
        w.active_plugin = None
        proc.deleteLater()
        if w.shutting_down or serial != w.serial:
            return
        try:
            if not args or args[0] != 0 or proc.exitStatus() != QProcess.ExitStatus.NormalExit:
                raise ValueError("Plugin failed")
            read()
            respond(w, output)
        except (ValueError, RecursionError) as error:
            w.show_notice(f"{path.stem} · {error}")

    proc.readyReadStandardOutput.connect(read)
    proc.finished.connect(finish)
    proc.errorOccurred.connect(
        lambda err: finish() if err == QProcess.ProcessError.FailedToStart else None
    )
    timer.timeout.connect(proc.kill)
    timer.start(5000)
    proc.start(str(path), [])
    proc.write(json.dumps(payload).encode() + b"\n")
    proc.closeWriteChannel()
