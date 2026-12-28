"""Named colour sets shared by the regular player and classic panels."""

import re
from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QColorDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from dialogs import PlayerDialog

ROLES = ("Frame", "Background", "Text", "Accent")
BUILTIN = {
    "Midnight": ("#38558d", "#101929", "#deebff", "#66d8ff"),
    "Forest": ("#267261", "#071e19", "#c7f7d8", "#8ff7a0"),
    "Copper": ("#b3562a", "#221611", "#fff0d9", "#ffad5c"),
    "Plum": ("#8448aa", "#21132d", "#f0e2ff", "#ff96ce"),
    "Glacier": ("#6b98c3", "#e6f4ff", "#152543", "#005db4"),
}


def valid_colors(colors):
    return (
        isinstance(colors, (list, tuple))
        and len(colors) == 4
        and all(isinstance(c, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", c) for c in colors)
    )


def blend(a, b, amount):
    first = QColor(a).getRgb()
    second = QColor(b).getRgb()
    return QColor(*(round(x + (y - x) * amount) for x, y in zip(first[:3], second[:3]))).name()


def ink(background):
    c = QColor(background)
    return "#131520" if 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue() > 145 else "#ffffff"


def palette(colors, dark, light):
    frame, bg, text, accent = colors
    base = light if ink(bg) != "#ffffff" else dark
    return dict(
        base,
        bg=bg,
        card=blend(bg, frame, 0.24),
        border=blend(bg, text, 0.32),
        text=text,
        muted=blend(bg, text, 0.76),
        accent=accent,
        ink=ink(accent),
        selected=blend(bg, accent, 0.25),
    )


def available(s):
    return BUILTIN | s["custom_themes"]


def menu(window, parent):
    groups = parent.addMenu(window.t("Colors"))
    chosen = window.s["color_theme"]
    for name, colors in {"": None, **available(window.s)}.items():
        if colors:
            swatch = QPixmap(24, 18)
            swatch.fill(QColor(colors[3]))
            item = groups.addAction(QIcon(swatch), name.replace("&", "&&"))
        else:
            item = groups.addAction(window.t("Original colors"))
        item.setCheckable(True)
        item.setChecked(name == chosen)
        item.triggered.connect(lambda checked=False, key=name: window.set_colors(key))
    groups.addSeparator()
    groups.addAction(window.t("Custom") + "…", lambda: edit(window))
    if window.s["custom_themes"]:
        remove = groups.addMenu(window.t("Delete preset"))
        for name in window.s["custom_themes"]:
            remove.addAction(name.replace("&", "&&"), partial(delete, window, name))


def delete(window, name):
    if (
        QMessageBox.question(
            window,
            window.t("Delete preset"),
            name.replace("<", "&lt;") + "?",
            defaultButton=QMessageBox.StandardButton.No,
        )
        != QMessageBox.StandardButton.Yes
    ):
        return
    window.s["custom_themes"] = {k: v for k, v in window.s["custom_themes"].items() if k != name}
    if window.s["color_theme"] == name:
        window.set_colors("")
    window.dirty()


def edit(window):
    dialog = ColorEditor(window)
    try:
        if dialog.exec():
            name = dialog.name.text().strip()
            window.s["custom_themes"] = {**window.s["custom_themes"], name: dialog.values()}
            window.set_colors(name)
        else:
            window.preview_colors(available(window.s).get(window.s["color_theme"]))
    finally:
        dialog.deleteLater()


class ColorEditor(PlayerDialog):
    def __init__(self, window):
        super().__init__(window)
        self.w = window
        self.setWindowTitle(window.t("Colors"))
        self.setMinimumWidth(390)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)
        title = QLabel(self.windowTitle())
        title.setObjectName("brand")
        layout.addWidget(title)
        self.name = QLineEdit()
        self.name.setMaxLength(64)
        self.name.setPlaceholderText(window.t("Name"))
        self.name.setAccessibleName(window.t("Name"))
        self.name.setText(
            window.s["color_theme"]
            if window.s["color_theme"] in window.s["custom_themes"]
            else window.t("Custom")
        )
        self.name.selectAll()
        layout.addWidget(self.name)
        self.sample = QLabel("   LinuxWinamp    •    01:23")
        self.sample.setMinimumHeight(57)
        layout.addWidget(self.sample)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(9)
        layout.addLayout(grid)
        self.fields = []
        self.buttons = []
        for i, role in enumerate(ROLES):
            grid.addWidget(QLabel(window.t(role)), i, 0)
            btn = QPushButton()
            btn.setAccessibleName(window.t(role))
            btn.setFixedSize(72, 31)
            btn.setAutoDefault(False)
            btn.clicked.connect(partial(self.pick, i))
            grid.addWidget(btn, i, 1)
            field = QLineEdit()
            field.setAccessibleName(window.t(role))
            field.setMaxLength(7)
            field.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            field.setText((window.colors or BUILTIN["Midnight"])[i])
            grid.addWidget(field, i, 2)
            self.buttons.append(btn)
            self.fields.append(field)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox()
        buttons.addButton(window.t("Cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        self.save = buttons.addButton(window.t("Save"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.save.setObjectName("primary")
        self.save.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for field in [self.name, *self.fields]:
            field.textChanged.connect(self.preview)
        self.preview()

    def values(self):
        return [field.text().lower() for field in self.fields]

    def pick(self, index):
        field = self.fields[index]
        value = QColor(field.text())
        chosen = QColorDialog.getColor(
            value if value.isValid() else QColor("#ffffff"),
            self,
            self.w.t(ROLES[index]),
            QColorDialog.ColorDialogOption.DontUseNativeDialog,
        )
        if chosen.isValid():
            field.setText(chosen.name())

    def preview(self):
        name = self.name.text().strip()
        taken = (
            any(
                k.casefold() == name.casefold() and k != self.w.s["color_theme"]
                for k in available(self.w.s)
            )
            or name in BUILTIN
        )
        colors = self.values()
        valid = valid_colors(colors)
        self.save.setEnabled(bool(name) and not taken and valid)
        self.message.setText(self.w.t("Name already used") if taken else "" if valid else "#RRGGBB")
        self.message.setVisible(bool(self.message.text()))
        if not valid:
            return
        frame, bg, text, accent = colors
        for button, color in zip(self.buttons, colors):
            button.setStyleSheet(
                f"background:{color}; border:1px solid #808088; border-radius:6px;"
            )
        self.sample.setStyleSheet(
            f"background:{bg};color:{text};border:3px solid {frame};border-radius:8px;font-size:16px;"
        )
        self.sample.setText(
            f"&nbsp;&nbsp;<b>LinuxWinamp</b> &nbsp; <span style='color:{accent}'>▮▮▮▮▮ &nbsp; 01:23</span>"
        )
        if list(self.w.colors or ()) != colors:
            self.w.preview_colors(colors)
