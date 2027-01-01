"""Portable appearance data, MilkDrop editing and monitor placement."""

import json
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QPainter
from PyQt6.QtWidgets import QFileDialog, QPlainTextEdit


def theme_data(w):
    from state import valid_layout

    layout = valid_layout(w.s)
    if w.desk:
        layout["skin_positions"] = w.desk.positions()
    return {
        "linxamp": 1,
        "theme": w.s["theme"],
        "palette": w.s["color_theme"],
        "colors": w.s["custom_themes"],
        "layout": layout,
    }


def apply_theme(w, data):
    import themes
    from state import valid_layout

    if (
        not isinstance(data, dict)
        or data.get("linxamp") != 1
        or not isinstance(data.get("layout"), dict)
    ):
        raise ValueError("Invalid LinxAmp theme")
    colors = data.get("colors")
    if (
        not isinstance(colors, dict)
        or len(colors) > 512
        or not all(
            isinstance(k, str)
            and 0 < len(k) <= 64
            and k.isprintable()
            and k.strip()
            and k not in themes.BUILTIN
            and themes.valid_colors(v)
            for k, v in colors.items()
        )
    ):
        raise ValueError("Invalid colors")
    merged = w.s["custom_themes"].copy()
    selected = data.get("palette", "")
    for key, value in colors.items():
        name = key
        counter = 1
        while name in merged and list(merged[name]) != list(value):
            name = key[:55] + f" ({counter})"
            counter += 1
        merged[name] = value
        if key == data.get("palette"):
            selected = name
    if data.get("theme") not in ("System", "Dark", "Light") or not isinstance(selected, str):
        raise ValueError("Invalid theme")
    layout = valid_layout(data["layout"])
    w.s.update(layout, theme=data["theme"], custom_themes=merged)
    w.set_colors(selected if selected in themes.available(w.s) else "")
    if w.desk:
        w.desk.arrange()
        w.desk.restore_positions()
        w.desk.sync()
    w.dirty()


def transfer(w, save):
    choose = QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
    path, _ = choose(w, w.t("Colors"), "", "LinxAmp (*.json)")
    if not path:
        return
    try:
        if save:
            with Path(path).open("x", encoding="utf-8") as file:
                json.dump(theme_data(w), file, ensure_ascii=False, indent=2)
        else:
            with Path(path).open("rb") as file:
                raw = file.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Theme too large")
            apply_theme(w, json.loads(raw))
    except (ValueError, OSError, RecursionError) as error:
        w.error(str(error))


def edit_milk(panel):
    import modern_milk
    import modern_presets

    w = panel.w
    name = modern_presets.current(panel, "MilkDrop")
    raw = modern_milk.EXAMPLES.get(name)
    try:
        if raw is None:
            with Path(name).open("rb") as src:
                raw = src.read(modern_milk.MAX_FILE + 1)
        if len(raw) > modern_milk.MAX_FILE:
            raise ValueError("Preset too large")
        dlg, layout = w.dialog("MilkDrop")
        editor = QPlainTextEdit(raw.decode("utf-8-sig"))
        layout.addWidget(editor)
        dlg.resize(590, 410)
        if w.accept_dialog(dlg, layout):
            data = editor.toPlainText().encode()
            modern_milk.parse(data)
            path, _ = QFileDialog.getSaveFileName(w, "MilkDrop", "", "MilkDrop (*.milk)")
            if path:
                target = Path(path).with_suffix(".milk")
                with target.open("xb") as file:
                    file.write(data)
                modern_presets.activate(panel, "MilkDrop", str(target))
    except (ValueError, OSError) as exc:
        w.error(str(exc))


def monitor_menu(parent, window, create, title):
    screens = QGuiApplication.screens()
    if len(screens) < 2:
        return
    group = parent.addMenu(title)

    def move(screen):
        target = window() or create()
        target.showNormal()
        target.setScreen(screen)
        target.move(screen.availableGeometry().center() - target.rect().center())
        target.showFullScreen()

    for screen in screens:
        group.addAction(screen.name(), lambda checked=False, s=screen: move(s))


def toggle_gpu(panel):
    from PyQt6.QtGui import QOpenGLContext

    from modern_vis import detach, visual

    try:
        from PyQt6.QtOpenGLWidgets import QOpenGLWidget
    except ImportError as error:
        panel.w.error(str(error))
        return
    if not panel.visual_window:
        detach(panel)
    window = panel.visual_window
    if getattr(window, "gpu", None):
        window.gpu.hide()
        window.gpu.deleteLater()
        window.gpu = None
        return
    if QGuiApplication.platformName() in ("offscreen", "minimal") or not QOpenGLContext().create():
        panel.w.error("OpenGL")
        return

    class Canvas(QOpenGLWidget):
        def paintGL(self):
            with QPainter(self) as painter:
                visual(painter, panel, self.rect())

    window.gpu = Canvas(window)
    window.gpu.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    window.gpu.setGeometry(window.rect())
    window.gpu.show()
    window.dock_button.raise_()
