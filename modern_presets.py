"""Preset navigation shared by Modern's View menu, drawer and pop-out."""

from functools import partial
from pathlib import Path
from random import choice
from time import monotonic

from PyQt6.QtCore import QIODevice, QSaveFile
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QFileDialog

import modern_avs
import modern_milk
from media import VISUAL_MS
from playlists import music_location

ENGINES = {"MilkDrop": modern_milk, "AVS": modern_avs}
KEYS = {"MilkDrop": "modern_milk", "AVS": "modern_avs"}
EXT = {"MilkDrop": ".milk", "AVS": ".avs"}


def current(panel, engine):
    return panel.s[KEYS[engine]] or next(iter(ENGINES[engine].PRESETS))


def caption(panel):
    engine = panel.s["modern_effect"]
    name = current(panel, engine)
    return engine + " · " + (Path(name).stem if Path(name).is_absolute() else name)


def choices(panel, engine):
    return list(ENGINES[engine].PRESETS) + [
        path for path in panel.s["modern_recent"] if Path(path).suffix.lower() == EXT[engine]
    ]


def _renderer(engine, name):
    module = ENGINES[engine]
    if name in module.PRESETS:
        return module.Renderer(module.PRESETS[name])
    if not Path(name).is_absolute() or Path(name).suffix.lower() != EXT[engine]:
        raise ValueError(f"Expected a local {EXT[engine]} preset")
    return module.Renderer(module.load(name))


def activate(panel, engine, name, *, browsing=False):
    """Prepare a replacement before changing the playing preset or the drawer."""
    try:
        renderer = _renderer(engine, name)
    except (ValueError, OSError) as exc:
        if browsing:
            panel.w.show_notice(f"{engine} · {exc}")
        else:
            panel.w.error(f"{engine} · {Path(name).name}\n{exc}")
        return False

    from modern_menus import show_visuals

    panel.s[KEYS[engine]] = name
    if Path(name).is_absolute() and not browsing:
        recent = panel.s["modern_recent"]
        panel.s["modern_recent"] = ([name] + [p for p in recent if p != name])[:12]
    panel.preset_view = Display(engine, name, renderer)
    show_visuals(panel, engine)
    return True


def step(panel, delta):
    engine = panel.s["modern_effect"]
    names = choices(panel, engine)
    name = current(panel, engine)
    if not delta:
        target = choice([n for n in names if n != name] or names)
    else:
        pos = names.index(name) if name in names else -1
        target = names[(pos + delta) % len(names)]
    if not activate(panel, engine, target, browsing=True):
        # A removable volume can vanish during a random or timed change.
        # Keep the working frame and allow Next to advance past the missing file.
        panel.s["modern_recent"] = [p for p in panel.s["modern_recent"] if p != target]
        panel.w.dirty()


def open_preset(panel, engine):
    ext = EXT[engine]
    path, _ = QFileDialog.getOpenFileName(
        panel.visual_window or panel.window(),
        engine + " · " + panel.w.t("Open files"),
        music_location(),
        f"{engine} (*{ext} *{ext.upper()})",
    )
    if path:
        activate(panel, engine, path)


def export(panel, engine, name):
    ext = EXT[engine]
    path, _ = QFileDialog.getSaveFileName(
        panel.visual_window or panel.window(),
        engine + " · " + panel.w.t("Save"),
        music_location(name + ext),
        f"{engine} (*{ext})",
    )
    if not path:
        return
    data = ENGINES[engine].EXAMPLES[name]
    file = QSaveFile(path)
    if (
        not file.open(QIODevice.OpenModeFlag.WriteOnly)
        or file.write(data) != len(data)
        or not file.commit()
    ):
        panel.w.error(file.errorString())
        return
    panel.w.show_notice(f"{engine} · {Path(path).name}")


def forget(panel, engine):
    panel.s["modern_recent"] = [
        p for p in panel.s["modern_recent"] if Path(p).suffix.lower() != EXT[engine]
    ]
    if Path(current(panel, engine)).is_absolute():
        panel.s[KEYS[engine]] = ""
        if panel.s["modern_effect"] == engine:
            panel.preset_view = None
            panel.update_display("spectrum")
    panel.w.dirty()


def add_menus(panel, menu):
    from classic import action

    menu.addSeparator()
    for engine, module in ENGINES.items():
        sub = menu.addMenu(engine)
        active = panel.s["modern_effect"] == engine
        sub.menuAction().setCheckable(True)
        sub.menuAction().setChecked(active)
        for name in module.PRESETS:
            action(
                sub,
                name,
                partial(activate, panel, engine, name),
                active and name == current(panel, engine),
            )
        sub.addSeparator()
        action(
            sub,
            panel.w.t("Open files") + "…  (*" + EXT[engine] + ")",
            partial(open_preset, panel, engine),
        )
        saving = sub.addMenu(panel.w.t("Save") + "…")
        for name in module.EXAMPLES:
            action(saving, name, partial(export, panel, engine, name))
        local = choices(panel, engine)[len(module.PRESETS) :]
        if local:
            sub.addSeparator()
            for path in local:
                title = Path(path).name.replace("&", "&&")
                action(
                    sub,
                    title,
                    partial(activate, panel, engine, path),
                    active and path == current(panel, engine),
                )
                sub.actions()[-1].setToolTip(path)
            action(sub, panel.w.t("Clear"), partial(forget, panel, engine))


class Display:
    """One current frame, one decoder, no extra refresh timer."""

    def __init__(self, engine, name, renderer):
        self.key = engine, name
        self.renderer = renderer
        self.last = None
        self.frame = QImage()

    def image(self, panel, width, height):
        if (width, height) != (self.frame.width(), self.frame.height()):
            resized = self.renderer.resize(width, height)
            if not self.frame.isNull():
                self.frame = resized
        now = monotonic()
        dt = now - self.last if self.last is not None else VISUAL_MS / 1000
        active = panel.w.engine.state == "Playing" and panel.w.engine.visual_mode == "preset"
        if not self.frame.isNull() and (not active or dt * 1000 < 0.75 * VISUAL_MS):
            return self.frame
        self.last = now
        # Only timed browsing has a known preset duration. Count rendered
        # playback time so pausing or hiding the drawer freezes progress.
        if self.key[0] == "MilkDrop":
            timer = getattr(panel, "random_vis", None)
            self.renderer.progress = (
                min(1.0, self.renderer.time * 1000 / max(1, timer.interval())) if timer else 0.0
            )
        wave = getattr(panel, "preset_wave", None) if active else None
        self.frame = self.renderer.render(wave or ([], []), panel.w.scope.data, min(dt, 0.08))
        return self.frame


def image(panel, width, height):
    engine = panel.s["modern_effect"]
    name = current(panel, engine)
    display = getattr(panel, "preset_view", None)
    if display is None or display.key != (engine, name):
        try:
            renderer = _renderer(engine, name)
        except (ValueError, OSError) as exc:
            # The last saved file is gone or no longer compatible. Defer
            # any UI changes until Qt has finished painting this window.
            from PyQt6.QtCore import QTimer

            panel.s[KEYS[engine]] = ""
            name = current(panel, engine)
            renderer = _renderer(engine, name)
            panel.w.dirty()
            QTimer.singleShot(0, partial(panel.w.show_notice, f"{engine} · {exc}"))
        panel.preset_view = display = Display(engine, name, renderer)
    return display.image(panel, width, height)
