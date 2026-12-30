"""Modeless Modern tools that share the existing EQ and loaded cover."""

from PyQt6.QtCore import QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QListWidget, QPushButton, QVBoxLayout

from dialogs import PlayerDialog
from equalizer import PRESETS
from modern_menus import title

_LOAD = {
    "en": "Load",
    "ro": "Încarcă",
    "de": "Laden",
    "es": "Cargar",
    "fr": "Charger",
    "it": "Carica",
    "pt": "Carregar",
    "ru": "Загрузить",
    "zh": "加载",
    "ja": "読み込む",
    "ar": "تحميل",
    "hi": "लोड करें",
}


def choose_preset(w):
    if existing := getattr(w, "preset_window", None):
        existing.raise_()
        existing.activateWindow()
        return
    dialog = w.preset_window = PlayerDialog(w)
    english = w.s["lang"] == "en"
    dialog.setWindowTitle("Load EQ preset" if english else w.t("Browse presets"))
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    layout = QVBoxLayout(dialog)
    names = QListWidget(dialog)
    names.setObjectName("modernPresets")
    names.setStyleSheet("""
        QListWidget#modernPresets {background:white;color:black;border:1px solid #718196;
            font:11px 'Liberation Sans'; selection-color:white;selection-background-color:#376ac6;}
        QListWidget#modernPresets::item {padding:0px; height:13px;}
    """)
    names.addItems(sorted(PRESETS, key=str.casefold))
    names.addItems(sorted(w.s["presets"], key=str.casefold))
    current = names.findItems(w.eq_preset_name() or "", Qt.MatchFlag.MatchExactly)
    if current:
        names.setCurrentItem(current[0])
    layout.addWidget(names)
    buttons = QHBoxLayout()
    buttons.setSpacing(18)
    buttons.addStretch()
    load = QPushButton(_LOAD.get(w.s["lang"], "Load"))
    cancel = QPushButton(w.t("Cancel"))
    buttons.addWidget(load)
    buttons.addWidget(cancel)
    buttons.addStretch()
    load.setDefault(True)
    load.setEnabled(names.currentItem() is not None)
    names.currentRowChanged.connect(lambda index: load.setEnabled(index >= 0))

    def apply():
        item = names.currentItem()
        if item and (item.text() in PRESETS or item.text() in w.s["presets"]):
            w.apply_eq_preset(item.text())
            dialog.accept()

    names.itemActivated.connect(apply)
    load.clicked.connect(apply)
    cancel.clicked.connect(dialog.reject)
    layout.addLayout(buttons)
    dialog.finished.connect(lambda: setattr(w, "preset_window", None))
    dialog.setStyleSheet(
        "QDialog {background:#ece9d8;} QPushButton {background:#eeeeee;color:#111; border:1px solid #627897;border-radius:3px;min-width:57px;min-height:17px;padding:1px 5px;font:11px 'Liberation Sans';} QPushButton:default {border:1px solid #295aa0;} QPushButton:pressed {background:#b3cae5;}"
    )
    dialog.resize(212, 224)
    dialog.show()
    names.setFocus()


class Cover(PlayerDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(title(w, "Album Art"))
        self.resize(320, 320)
        self.finished.connect(lambda: setattr(w, "album_window", None))
        self.poll = QTimer(self)
        self.poll.setInterval(350)
        self.poll.timeout.connect(self.refresh)
        self.key = None

    def refresh(self):
        key = (self.w.art.art.cacheKey(), self.w.src, self.w.s["color_theme"])
        if key != self.key:
            self.key = key
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(self.w.colors[1] if self.w.colors else "#1c3d7d"))
            art = self.w.art.art
            if art.isNull():
                # Match the Library placeholder until the existing artwork job finishes.
                self.w.art.render(p, self.rect().center() - self.w.art.rect().center())
                return
            area = QRect()
            area.setSize(art.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio))
            area.moveCenter(self.rect().center())
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(area, art)


def album(w):
    if getattr(w, "album_window", None):
        w.album_window.close()
    else:
        w.album_window = Cover(w)
        w.album_window.show()
