"""Focus traversal for independent windows and painted skin controls."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPen
from PyQt6.QtWidgets import QApplication


def cycle_windows(w, current, step):
    if QApplication.activeModalWidget() or QApplication.activePopupWidget():
        return False
    tools = w.visible_tools()
    if w.desk:
        extra = getattr(w.desk.panels["main"], "visual_window", None)
        if extra and extra.isVisible() and extra not in tools:
            tools.append(extra)
    windows = [win for win in (w, *tools) if win.isVisible() and not win.isMinimized()]
    if current not in windows or len(windows) < 2:
        return False
    target = windows[(windows.index(current) + step) % len(windows)]
    target.raise_()
    target.activateWindow()
    child = target.focusWidget()
    if not child or not child.isVisible():
        child = w.desk.panels[w.desk.focus_key()] if target is w and w.desk else target
        if not child.isVisible() or child.window() is not target:
            child = target
    child.setFocus(Qt.FocusReason.ShortcutFocusReason)
    return True


def clear(panel):
    if panel.key_control:
        panel.key_control = None
        panel.setAccessibleName(panel.windowTitle())
        panel.setAccessibleDescription("")
        panel.hover_control(None)
        panel.update()


def focus(panel, name):
    panel.setFocus(Qt.FocusReason.TabFocusReason)
    panel.key_control = name
    panel.hover_control(name)
    caption = panel.describe_control(name) or panel.w.t(name)
    panel.setAccessibleName(caption.split("   ")[0].replace("&", ""))
    panel.setAccessibleDescription(caption)
    panel.update()


def draw(panel, p):
    if panel.key_control not in panel.controls or not panel.hasFocus():
        return
    rect = panel.controls[panel.key_control][0]
    box = QRectF(
        rect.x() * panel.scale,
        rect.y() * panel.scale,
        rect.width() * panel.scale,
        rect.height() * panel.scale,
    )
    box = box.intersected(QRectF(panel.rect())).adjusted(1.5, 1.5, -1.5, -1.5)
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    for color, width in (("#101216", 3), (panel.desk.ui["accent"], 1.5)):
        p.setPen(QPen(QColor(color), width))
        p.drawRoundedRect(box, 3, 3)
    p.restore()


def adjust(panel, name, direction, fine):
    w = panel.w
    if name == "Volume":
        w.set_volume(w.s["volume"] + direction * (1 if fine else 5))
    elif name == "Balance":
        w.option("balance", max(-100, min(100, w.s["balance"] + direction * (1 if fine else 5))))
    elif name == "Jump to time":
        w.engine.seek(w.engine.position + direction * (1 if fine else 5))
    elif panel.key == "eq" and (index := panel.gain_index(name)) is not None:
        value = w.s["eq"][index] + direction * (0.1 if fine else 1)
        panel.set_gain(index, max(-12, min(12, round(value, 1))))
        panel.setAccessibleDescription(panel.gain_text(index))
    else:
        return False
    return True


def navigate(w, obj, event):
    key = event.key()
    mods = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
    shift = Qt.KeyboardModifier.ShiftModifier
    tab = key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
    backwards = bool(mods & shift) or key == Qt.Key.Key_Backtab
    if tab and mods & ~shift == Qt.KeyboardModifier.ControlModifier:
        return cycle_windows(w, obj.window(), -1 if backwards else 1)
    if not w.desk or mods & ~shift:
        return False
    panels = w.desk.panels
    if obj is w:
        panel = panels[w.desk.focus_key()]
    elif obj in panels.values():
        panel = obj
    else:
        return False
    if tab:
        choices = []
        for current in panels.values():
            if current.window() is not obj.window() or not current.isVisible():
                continue
            controls = sorted(
                current.controls.items(), key=lambda entry: (entry[1][0].y(), entry[1][0].x())
            )
            for name, (rect, click, drag, reset) in controls:
                if not rect.isEmpty() and (click or drag or reset):
                    choices.append((current, name))
        if not choices:
            return False
        active = (panel, panel.key_control)
        index = choices.index(active) if active in choices else (0 if backwards else -1)
        focus(*choices[(index + (-1 if backwards else 1)) % len(choices)])
        return True
    name = panel.key_control
    if not name or name not in panel.controls:
        return False
    _, click, drag, reset = panel.controls[name]
    if key == Qt.Key.Key_Escape:
        clear(panel)
        return True
    if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
        if not event.isAutoRepeat():
            if name == "Jump to time":
                w.jump_time()
            elif click and not drag:
                click()
            elif reset:
                reset()
        return True
    if key in (Qt.Key.Key_Up, Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_Left):
        direction = 1 if key in (Qt.Key.Key_Up, Qt.Key.Key_Right) else -1
        return adjust(panel, name, direction, bool(mods & shift))
    return False
