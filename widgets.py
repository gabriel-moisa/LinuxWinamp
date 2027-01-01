"""Drawing and controls shared by the player and its dialogs."""

import math
import os
import time
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from PyQt6.QtCore import (
    QAbstractTableModel,
    QBuffer,
    QDir,
    QIODevice,
    QItemSelection,
    QModelIndex,
    QObject,
    QProcess,
    QRectF,
    QSize,
    Qt,
    QTemporaryDir,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QRegion,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QStyle,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from columns import DATES, FIELDS, STATISTICS, field_value
from media import ROOT, VISUAL_MS, basic_info, cover
from player import clock
from skin import modern_path
from themes import blend, ink
from ui_graphics import FAMILY, svg_symbol

DARK = {
    "bg": "#20202b",
    "card": "#2f2f3d",
    "border": "#474753",
    "text": "#ffffff",
    "panel": "rgba(20,21,34,90)",
    "rim": "rgba(255,255,255,42)",
    "field": "rgba(0,0,0,42)",
    "muted": "#d6d5e0",
    "accent": "#ffad83",
    "hover": "rgba(255,255,255,24)",
    "selected": "rgba(255,167,133,35)",
    "rail": "rgba(255,255,255,56)",
    "ink": "#21150e",
}
LIGHT = {
    "bg": "#f3f4f6",
    "card": "#ffffff",
    "border": "#dcdde2",
    "text": "#1d1d23",
    "muted": "#434359",
    "accent": "#ad3908",
    "hover": "rgba(22,21,49,18)",
    "selected": "rgba(255,147,95,53)",
    "panel": "rgba(255,255,255,120)",
    "rim": "rgba(255,255,255,215)",
    "field": "rgba(255,255,255,110)",
    "rail": "#d0d2db",
    "ink": "#ffffff",
}


def stylesheet(c, *, classic=False):
    def glyph(name, background):
        # QSS renders SVG currentColor as black even on a dark field.
        variant = "-light" if ink(background) == "#ffffff" else ""
        return ROOT / "icons" / f"{name}{variant}.svg"

    # Navigation remains legible even while previewing a low contrast palette.
    menu_text = ink(c["card"]) if ink(c["text"]) == ink(c["card"]) else c["text"]
    extra = ""
    if classic:
        extra = """
        QMenu, QComboBox QAbstractItemView, QDialog QListView, QTableView#jumpResults {{border-radius:3px;}}
        QMenu {{padding:4px;}}
        QMenu::item {{padding:5px 20px 5px 10px; border-radius:2px;}}
        QMenu::item:selected, QComboBox QAbstractItemView::item:selected {{
            background:{selected}; color:{nav}; }}
        QDialog QLabel#brand {{font-size:16px; color:{accent};}}
        QDialog QPushButton {{min-height:26px; padding:0 10px; background:{card};
            border:1px solid {border}; border-radius:3px;}}
        QDialog QPushButton:hover {{border-color:{accent}; background:{selected};}}
        QDialog QPushButton:pressed {{background:{hover};}}
        QDialog QListView, QTableView#jumpResults {{background:{bg}; border-color:{border}; padding:2px;}}
        QDialog QLineEdit, QDialog QComboBox, QDialog QSpinBox, QDialog QDoubleSpinBox {{
            background:{card}; border:1px solid {border}; border-radius:3px; padding:5px 7px; }}
        QDialog QLineEdit:focus, QDialog QComboBox:focus {{border-color:{accent};}}
        QDialog QScrollBar::handle {{background:{border}; border-radius:2px;}}
        """
    return (
        """
    QWidget {{ color: {text}; font-family: "{family}"; font-size: 14px; }}
    QMainWindow {{ background:transparent; }} QDialog {{ background: {bg}; }}
    QFrame#card {{background:{panel}; border:1px solid {rim}; border-radius:16px;}}
    QListView, QTableView#jumpResults {{background:{card}; border:1px solid {border}; border-radius:8px; padding:4px;}}
    QListView::item, QTableView#jumpResults::item {{padding:5px 7px; border-radius:4px;}}
    QListView::item:selected, QTableView#jumpResults::item:selected {{background:{accent};color:{ink};}}
    QMenu, QComboBox QAbstractItemView {{
      background:{card}; border: 1px solid {border}; border-radius:14px; }}
    QLabel {{background:transparent;}}
    QLabel#title {{font-size:25px; font-weight:700;}}
    QLabel#brand {{font-size:20px; font-weight:700;}}
    QLabel#artist {{font-size:16px; color:{muted};}}
    QLabel#minor {{font-size:12px; color:{muted};}}
    QLabel#clock {{font-family:monospace; font-size:13px; color:{muted};}}
    QLabel#accent {{font-size:12px; font-weight:600; color:{accent};}}
    QPushButton {{border:none; border-radius:8px; padding: 0 8px; background:transparent;}}
    QPushButton#icon {{padding:0;}}
    QPushButton#chip {{background:{panel}; border:1px solid {rim}; border-radius:10px; padding:0 12px;}}
    QDoubleSpinBox#gain {{background:{field}; color:{accent}; font-size:12px;
      border:1px solid {rim}; border-radius:6px; padding:4px 0;}}
    QDoubleSpinBox#gain:focus {{border:1px solid {accent};}}
    QComboBox, QSpinBox, QDoubleSpinBox {{border:1px solid {border};
      background:{card}; border-radius:8px; padding:5px 10px;}}
    QComboBox::drop-down {{width:24px; border:none; background:transparent;}}
    QDialog[settingsFields="true"] QComboBox, QDialog[settingsFields="true"] QSpinBox, QDialog[settingsFields="true"] QDoubleSpinBox {{
        padding-right:26px;}}
    QDialog[settingsFields="true"] QSpinBox::up-button, QDialog[settingsFields="true"] QDoubleSpinBox::up-button,
    QDialog[settingsFields="true"] QSpinBox::down-button, QDialog[settingsFields="true"] QDoubleSpinBox::down-button {{
        subcontrol-origin:border; width:24px; border:none; background:transparent; padding:0;}}
    QDialog[settingsFields="true"] QSpinBox::up-button, QDialog[settingsFields="true"] QDoubleSpinBox::up-button {{
        subcontrol-position:top right;}}
    QDialog[settingsFields="true"] QSpinBox::down-button, QDialog[settingsFields="true"] QDoubleSpinBox::down-button {{
        subcontrol-position:bottom right;}}
    QComboBox::down-arrow, QDialog[settingsFields="true"] QSpinBox::down-arrow,
    QDialog[settingsFields="true"] QDoubleSpinBox::down-arrow {{
        width:16px; height:16px; image:url("{down}");}}
    QDialog[settingsFields="true"] QSpinBox::up-arrow, QDialog[settingsFields="true"] QDoubleSpinBox::up-arrow {{
        width:16px; height:16px; image:url("{up}");}}
    QPushButton:hover, QPushButton#chip:hover, QPushButton:pressed {{background:{hover};}}
    QPushButton#caption, QPushButton#closeWindow {{padding:0; border-radius:4px;}}
    QPushButton#closeWindow:hover {{background:#c42b1c;}}
    QPushButton#closeWindow:pressed {{background:#a51d14;}}
    QDialog#columns QCheckBox, QDialog[settingsFields="true"] QCheckBox {{spacing:8px;}}
    QDialog#columns QCheckBox::indicator, QDialog[settingsFields="true"] QCheckBox::indicator {{
      width:15px; height:15px; border-radius:4px;
      border:1px solid {muted}; background:{field};}}
    QDialog#columns QCheckBox::indicator:checked, QDialog[settingsFields="true"] QCheckBox::indicator:checked {{
      background:{accent}; border-color:{accent};
      image:url("{check}");}}
    QDialog#columns QCheckBox::indicator:hover, QDialog[settingsFields="true"] QCheckBox::indicator:hover {{
      border-color:{accent};}}
    QDialog[settingsFields="true"] QCheckBox:disabled {{color:{muted};}}
    QDialogButtonBox QPushButton {{min-height:30px; padding:0 12px; background:{card};
        border:1px solid {border};}}
    QDialogButtonBox QPushButton:hover {{border-color:{accent};}}
    QPushButton#audioOutput {{min-height:28px; padding:0 26px 0 10px; text-align:left;
        background:{card}; border:1px solid {border};}}
    QPushButton#audioOutput::menu-indicator {{image:url("{down}"); width:16px; height:16px;
        subcontrol-origin:padding; subcontrol-position:center right; right:5px;}}
    QPushButton#audioOutput:hover {{border-color:{accent}; background:{hover};}}
    QPushButton#formAction {{min-height:28px; padding:0 10px; background:{card};
        border:1px solid {border};}}
    QPushButton#formAction:hover {{border-color:{accent}; background:{hover};}}
    QPushButton#formAction:disabled {{color:{muted}; background:transparent;}}
    QDialog#batchTags QPushButton#primary, QDialog#batchConversion QPushButton#primary,
    QDialog#gainDialog QPushButton#primary {{min-height:28px; padding:0 10px;
      border:1px solid {border};}}
    QTableView#gainReview::indicator, QListWidget#syncLists::indicator {{width:15px; height:15px; background:{field};
        border:1px solid {muted}; border-radius:4px;}}
    QTableView#gainReview::indicator:checked, QListWidget#syncLists::indicator:checked {{background:{accent}; border-color:{accent};
        image:url("{check}");}}
    QTableView#gainReview::indicator:hover, QListWidget#syncLists::indicator:hover {{border-color:{accent};}}
    QTableView#gainReview::indicator:disabled, QListWidget#syncLists::indicator:disabled {{border-color:{border};}}
    QDialog#batchConversion QProgressBar, QDialog#portableFolders QProgressBar {{background:{rail}; border:0; border-radius:3px;}}
    QDialog#batchConversion QProgressBar::chunk, QDialog#portableFolders QProgressBar::chunk {{background:{accent}; border-radius:3px;}}
    QDialog#columns QPushButton {{min-height:32px; padding:0 12px;}}
    QPushButton#saveColumns:enabled, QPushButton#primary:enabled {{background:{accent}; color:{ink}; font-weight:600;}}
    QScrollBar:horizontal {{height:9px; background:transparent;}}
    QScrollBar::handle:horizontal {{background:{rail}; border-radius:4px; min-width:24px;}}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{width:0;}}
    QPushButton:checked {{background:{selected}; color:{accent};}}
    QPushButton:focus {{border:1px solid {accent};}}
    QPushButton#play {{background:{accent}; border-radius:25px; padding:0;}}
    QPushButton#play:hover {{background:{highlight};}}
    QPushButton:disabled {{color:{muted};}}
    QMenu {{ color:{nav}; padding:5px; border-radius:7px; }}
    QMenu::item {{padding:7px 22px 7px 12px; border-radius:4px;}}
    QMenu::item:selected, QComboBox QAbstractItemView::item:selected {{background:{hover};}}
    QMenu::separator {{height:1px; background:{border}; margin:4px;}}
    QLineEdit {{background:{field}; padding:6px 9px; border:1px solid {rim};
      lineedit-clear-button-icon:url("{clear}");
      border-radius:8px; selection-background-color:{accent}; selection-color:{ink};}}
    QLineEdit:focus {{border:1px solid {accent};}}
    QDialog#batchTags QPlainTextEdit, QDialog#batchConversion QPlainTextEdit {{background:{card}; color:{nav};
      selection-background-color:{accent}; selection-color:{ink};
      border:1px solid {border}; border-radius:5px; padding:6px;}}
    QDialog#batchTags QLineEdit:disabled, QDialog#batchTags QPushButton:disabled,
    QDialog#podcastLibrary QPushButton:disabled, QDialog#portableFolders QPushButton:disabled,
    QWidget#frontCover QPushButton:disabled {{color:{inactive}; border-color:{rim};}}
    QWidget#frontCover QLabel#coverPreview {{background:{card}; border-radius:5px;}}
    QTableView {{background:transparent; border:none; outline:none;
      selection-background-color:{selected}; selection-color:{text};}}
    QTableView::item {{border:0; padding:0 6px;}}
    QTableView::item:hover {{background:{hover};}}
    QHeaderView {{background:transparent; border:none; padding:0;}}
    QHeaderView::section {{background:transparent; color:{muted};
      border:none; font-size:12px; font-weight:600; padding:6px; }}
    QHeaderView::section {{border-bottom:1px solid rgba(140,140,158,66);}}
    QTabWidget#podcastTabs::pane {{background:{bg}; border:1px solid {border}; border-radius:4px;}}
    QTabWidget#podcastTabs QTabBar::tab {{background:{card}; color:{nav}; padding:5px 12px;
      border-top-left-radius:4px; border-top-right-radius:4px; margin-right:3px;}}
    QTabWidget#podcastTabs QTabBar::tab:hover {{background:{hover};}}
    QTabWidget#podcastTabs QTabBar::tab:selected {{background:{accent}; color:{ink};}}
    QTreeWidget#associationTypes, QTreeWidget#transferRows {{background:{card};color:{nav};border:1px solid {border};border-radius:8px;}}
    QTreeWidget#associationTypes::item, QTreeWidget#transferRows::item {{min-height:27px; padding:2px;}}
    QTreeWidget#associationTypes::item:hover, QTreeWidget#transferRows::item:hover {{background:{hover};}}
    QTreeWidget#associationTypes::item:selected, QTreeWidget#transferRows::item:selected {{background:{selected}; color:{text};}}
    QTreeWidget#associationTypes::indicator:unchecked {{border:1px solid {muted}; border-radius:2px;}}
    QTreeWidget#associationTypes QHeaderView::section, QTreeWidget#transferRows QHeaderView::section {{background:{card}; color:{nav};}}
    QScrollBar:vertical {{ width:9px; background:transparent;}}
    QScrollBar::handle:vertical {{background:{rail}; border-radius:4px; min-height:24px;}}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0;}}
    QSlider::groove:horizontal {{ background:{rail}; height:5px; border-radius:2px; }}
    QSlider::sub-page:horizontal {{ background:{accent}; border-radius:2px; }}
    QSlider::handle:horizontal {{ width:13px; margin:-4px 0; border-radius:6px; background:{accent};}}
    QSlider::groove:vertical {{width:5px; border-radius:2px; background:{rail};}}
    QSlider::add-page:vertical {{background:{accent}; border-radius:2px;}}
    QSlider::handle:vertical {{height:12px; margin:0 -4px; border-radius:6px; background:{text};}}
    QToolTip {{color:{text}; background:{card}; border:1px solid {border};}}
    """
        + extra
    ).format(
        family=FAMILY,
        inactive=blend(c["text"], c["bg"], 0.35),
        check=glyph("check", c["accent"]),
        clear=ROOT / "icons" / "clear.svg",
        up=glyph("chevron-up", c["card"]),
        down=glyph("chevron-down", c["card"]),
        nav=menu_text,
        highlight=blend(c["accent"], c["ink"], 0.16),
        **c,
    )


@lru_cache(maxsize=256)
def icon(name, color):
    renderer = svg_symbol(name, color)
    result = QIcon()
    # Native renditions avoid downsampling the fine strokes on small buttons.
    for size in (14, 16, 18, 20, 22, 23, 24, 32, 36, 44, 48, 64):
        image = QPixmap(size, size)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as p:
            renderer.render(p)
        result.addPixmap(image)
    return result


def rendered_icon(svg, size=64):
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg).render(p)
    p.end()
    return QIcon(pix)


def box(parent=None, vertical=False, gap=8, pad=0):
    layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(gap)
    return layout


def label(text="", style="minor"):
    obj = QLabel(text)
    obj.setObjectName(style)
    obj.setTextFormat(Qt.TextFormat.PlainText)
    return obj


class Elided(QLabel):
    def __init__(self, style):
        super().__init__()
        self.setObjectName(style)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.full = ""

    def show_text(self, text):
        self.full = text
        self.setToolTip(text)
        self.fit()

    def fit(self):
        self.setText(
            self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, self.width())
        )

    def resizeEvent(self, event):
        self.fit()


class Slider(QSlider):
    def __init__(self, low, high, value=0, vertical=False):
        super().__init__(Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal)
        self.setRange(low, high)
        self.setValue(value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if not vertical:
            self.setFixedHeight(21)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            horiz = self.orientation() == Qt.Orientation.Horizontal
            size = self.width() if horiz else self.height()
            pos = event.position().x() if horiz else size - event.position().y()
            if horiz and self.isRightToLeft():
                pos = size - pos
            self.setSliderDown(True)
            self.setSliderPosition(
                QStyle.sliderValueFromPosition(
                    self.minimum(), self.maximum(), round(pos - 6), max(1, size - 12)
                )
            )
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.setSliderDown(False)


def cover_preview(data):
    """Decode common raster covers at thumbnail size, away from the GUI thread."""
    if not data:
        return QImage()
    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    if bytes(reader.format()).lower() not in (b"png", b"jpeg", b"webp", b"bmp", b"gif"):
        return QImage()
    size = reader.size()
    if size.isEmpty() or size.width() * size.height() > 48_000_000:
        return QImage()
    if max(size.width(), size.height()) > 512:
        reader.setScaledSize(size.scaled(QSize(512, 512), Qt.AspectRatioMode.KeepAspectRatio))
    reader.setAutoTransform(True)
    return reader.read()


class ArtworkRequest(QObject):
    ready = pyqtSignal(QImage, object)

    def __init__(self, src, share):
        super().__init__()
        self.src = src
        self.share = share
        self.cancelled = False

    def run(self):
        if self.cancelled:
            return
        image = cover_preview(cover(self.src))
        preview = None
        if self.share and not self.cancelled and not image.isNull():
            # MPRIS consumers need a URL, even for an embedded image. Encode the
            # bounded preview off the UI thread and give each request its own URL.
            root = Path(os.getenv("XDG_RUNTIME_DIR") or QDir.tempPath())
            preview = QTemporaryDir(str(root / "linxamp-art-XXXXXX"))
            if not preview.isValid() or not image.save(preview.filePath("cover.png"), "PNG"):
                preview = None
        if not self.cancelled:
            self.ready.emit(image, preview)


class Art(QWidget):
    published = pyqtSignal()

    def __init__(self, pool, share=False):
        super().__init__()
        self.setFixedSize(112, 112)
        self.pool = pool
        self.share = share
        self.request = None
        self.preview = None
        self.art = QPixmap()

    def cancel(self):
        if self.request:
            self.request.cancelled = True
            self.request = None
        self.preview = None

    @property
    def url(self):
        if self.preview:
            return Path(self.preview.filePath("cover.png")).absolute().as_uri()

    def load(self, src):
        self.cancel()
        self.art = QPixmap()
        self.update()
        if src:
            self.request = ArtworkRequest(src, self.share)
            self.request.ready.connect(self.display)
            self.pool.start(self.request.run)

    def display(self, image, preview):
        if self.request and self.sender() is self.request:
            self.art = QPixmap.fromImage(image)
            self.update()
            self.preview = preview
            if preview:
                self.published.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        mask = QPainterPath()
        mask.addRoundedRect(r, 10, 10)
        p.setClipPath(mask)
        if not self.art.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            w, h = self.art.width(), self.art.height()
            side = min(w, h)
            p.drawPixmap(r, self.art, QRectF((w - side) / 2, (h - side) / 2, side, side))
            return
        p.scale(self.width() / 112, self.height() / 112)
        sky = QLinearGradient(0, 0, 85, 110)
        colors = getattr(self.window(), "colors", None)
        frame, bg, _, accent = colors or ("#733457", "#1c1732", "", "#ff8154")
        for t, c in [(0, bg), (0.5, frame), (1, accent)]:
            sky.setColorAt(t, QColor(c))
        p.fillRect(0, 0, 112, 112, sky)
        p.setPen(Qt.PenStyle.NoPen)
        sun = QLinearGradient(0, 14, 0, 73)
        sun.setColorAt(0, QColor(accent).lighter(130) if colors else QColor("#ffdf97"))
        sun.setColorAt(1, QColor(frame) if colors else QColor("#ff5a37"))
        p.setBrush(sun)
        p.drawEllipse(35, 15, 51, 51)
        for i in range(34):
            path = QPainterPath()
            path.moveTo(-2, 114)
            for x in range(-2, 116, 2):
                y = (
                    49
                    + i * 2.65
                    + 9 * math.sin(x * 0.057 + i * 0.112 - 1)
                    + 4 * math.cos(x * 0.087 - i * 0.065)
                    + 2 * math.cos(x * 0.16)
                )
                path.lineTo(x, y)
            path.lineTo(115, 114)
            if colors:
                fill = QColor(blend(frame, bg, i / 33))
                line = QColor(blend(accent, frame, i / 40))
            else:
                fill = QColor.fromHsv(260 - i, 144, 108 - i * 2)
                line = QColor.fromHsv(22 - i // 2, 142, 255 - i * 4)
            p.fillPath(path, fill)
            p.setPen(QPen(line, 0.72))
            p.drawPath(path)


@lru_cache(maxsize=8)
def spectrum_ranges(bins, bars):
    """Keep more display space for the low frequencies, with no gaps between bars."""
    edges = (int(bins * (i / bars) ** 2) for i in range(bars + 1))
    return tuple((left, max(left + 1, right)) for left, right in pairwise(edges))


class Scope(QWidget):
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(118, 70)
        self.setMaximumSize(282, 94)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.job = None
        self.preview_source = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.preview)
        self.envelope = []
        self.live = False
        self.waveform = False
        self.clear()

    def cancel(self):
        self.preview_timer.stop()
        if self.job:
            job, self.job = self.job, None
            self.preview_source = None
            job.kill()
            job.waitForFinished(1000)
            job.deleteLater()

    def idle_preview(self, src, info):
        if self.preview_source == src:
            return
        self.cancel()
        self.preview_source = None
        self.envelope = []
        if src and 0 < info["length"] <= 600:
            # Automatic track changes briefly pass through Stopped. Avoid
            # decoding a second copy of the song while playback starts.
            self.next_preview = src
            self.preview_timer.start(200)

    def preview(self):
        src = self.preview_source = self.next_preview
        if not Path(src).is_file():
            return
        job = self.job = QProcess(self)

        def done(code):
            if self.job != job:
                return
            self.job = None
            pcm = memoryview(bytes(job.readAllStandardOutput())).cast("h")
            job.deleteLater()
            if code or len(pcm) < 72:
                return
            n = len(pcm)
            levels = [sum(x * x for x in pcm[i * n // 72 : (i + 1) * n // 72]) for i in range(72)]
            peak = max(levels) or 1
            self.envelope = [v / peak for v in levels]
            self.update()

        job.finished.connect(done)
        job.start(
            "ffmpeg",
            [
                "-nostdin",
                "-v",
                "error",
                "-threads",
                "1",
                "-i",
                src,
                "-t",
                "600",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "1000",
                "-f",
                "s16le",
                "pipe:1",
            ],
        )

    def clear(self):
        self.spectrum_bins = None
        self.data = [0] * 48
        self.held_bands = [0] * 48
        self.levels = self.held_levels = (0, 0)
        self.vu_speed = [0.0, 0.0]
        self.wave = []
        self.update()

    def modern_settings(self):
        # The regular player and classic bitmap skins retain their own response.
        settings = getattr(self.window(), "s", {})
        return settings if modern_path(settings.get("skin")) else {}

    def stereo(self, left, right):
        self.levels = left, right
        settings = self.modern_settings()
        # Winamp Modern's peak moves on a 72-pixel scale every 16 ms. Adapt
        # its gravity or constant falloff to the engine's meter interval.
        ticks = VISUAL_MS / 16
        fall = (settings.get("modern_vu_falloff", 2) + 2) / 100 / 72
        smooth = settings.get("modern_vu_smooth", False)
        held = []
        for i, (level, peak) in enumerate(zip(self.levels, self.held_levels)):
            if smooth:
                acceleration = fall * ticks * ticks
                drop = self.vu_speed[i] + acceleration / 2
                self.vu_speed[i] += acceleration
            else:
                drop = fall * 60 * ticks if settings else 0.035
            peak = max(level, peak - drop)
            if not smooth or peak == level:
                self.vu_speed[i] = 0.0
            held.append(peak)
        self.held_levels = tuple(held)

    def receive(self, bins, wave):
        # Keep the latest post-master FFT for the drawer, before LCD falloff.
        # Each analyzer message owns a fresh list, even for a steady tone.
        self.spectrum_bins = bins or None
        if len(wave):
            self.wave = wave
            self.update()
            return
        settings = self.modern_settings()
        fall = (0.02, 0.035, 0.05, 0.07, 0.12)[settings.get("modern_analyzer_falloff", 3)]
        peak_fall = (0.008, 0.015, 0.025, 0.04, 0.06)[settings.get("modern_peak_falloff", 2)]
        for i, (start, stop) in enumerate(spectrum_ranges(len(bins), len(self.data))):
            db = max(bins[start:stop], default=-80)
            self.data[i] = min(1, max(self.data[i] - fall, (80 + db) / 72, 0))
            self.held_bands[i] = max(self.data[i], self.held_bands[i] - peak_fall)
        self.update()

    def mousePressEvent(self, event):
        self.clicked.emit()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(144, 144, 153, 42), 1, Qt.PenStyle.DotLine))
        for i in range(4):
            p.drawLine(0, i * (h // 4) + 2, w, i * (h // 4) + 2)
        grad = QLinearGradient(0, 0, 0, h)
        colors = getattr(self.window(), "colors", None)
        grad.setColorAt(0, QColor(colors[3]).lighter(135) if colors else QColor("#ffc56d"))
        grad.setColorAt(0.62, QColor(colors[3] if colors else "#ff8642"))
        grad.setColorAt(1, QColor(colors[0] if colors else "#e75941"))
        if not self.live and self.envelope:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            dx = w / len(self.envelope)
            for i, v in enumerate(self.envelope):
                height = max(4, v * h * 0.92)
                p.drawRoundedRect(QRectF(i * dx, (h - height) / 2, dx * 0.64, height), 1, 1)
        elif self.waveform:
            p.setPen(QPen(grad, 1.6))
            path = QPainterPath()
            path.moveTo(0, h / 2)
            for x in range(w):
                sample = self.wave[x * len(self.wave) // w] if len(self.wave) else 0
                path.lineTo(x, h * (0.5 - sample / 65536))
            p.drawPath(path)
        else:
            p.setBrush(grad)
            p.setPen(Qt.PenStyle.NoPen)
            dx = w / len(self.data)
            for i, v in enumerate(self.data):
                height = max(3, (h - 1) * v)
                p.drawRoundedRect(QRectF(i * dx, h - height, dx * 0.68, height), 1.2, 1.2)


class Video(QWidget):
    def __init__(self):
        super().__init__()
        self.resize(800, 450)
        self.frame = QImage()
        self.was_maximized = False
        self.notice = QTimer(self)
        self.notice.setSingleShot(True)
        self.notice.timeout.connect(self.update)
        self.message = ""

    def show_message(self, message):
        self.message = message
        self.notice.start(1900)
        self.update()

    def toggle_fullscreen(self):
        if self.isFullScreen():
            if self.was_maximized:
                self.showMaximized()
            else:
                self.showNormal()
        else:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()

    def reset(self, *, keep=False):
        if not keep:
            self.hide()
        elif self.isFullScreen():
            self.toggle_fullscreen()
        self.setWindowTitle("LinxAmp")
        self.frame = QImage()
        self.notice.stop()
        self.update()

    def display(self, frame):
        self.frame = frame
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_fullscreen()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.toggle_fullscreen()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.GlobalColor.black)
        if not self.frame.isNull():
            opts = self.controls.w.s if hasattr(self, "controls") else {}
            rotation = opts.get("rotation", 0)
            factor = opts.get("zoom", 100) / 100
            crop = opts.get("crop", 0) / 100
            source = QRectF(self.frame.rect())
            dy = source.height() * crop
            source.adjust(0, dy, 0, -dy)
            size = self.size()
            if rotation % 180:
                size.transpose()
            s = source.size().toSize().scaled(size, Qt.AspectRatioMode.KeepAspectRatio) * factor
            p.save()
            p.translate(self.width() / 2, self.height() / 2)
            p.rotate(rotation)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(
                QRectF(-s.width() / 2, -s.height() / 2, s.width(), s.height()), self.frame, source
            )
            p.restore()
        if hasattr(self, "controls"):
            self.controls.paint(p, self.rect())
        if self.notice.isActive():
            metrics = p.fontMetrics()
            text = metrics.elidedText(
                self.message, Qt.TextElideMode.ElideRight, max(0, self.width() - 48)
            )
            width = metrics.horizontalAdvance(text) + 24
            box = QRectF((self.width() - width) / 2, 12, width, metrics.height() + 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(12, 12, 18, 220))
            p.drawRoundedRect(box, 8, 8)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)


class Glass(QWidget):
    """Translucent client area. The compositor blends the desktop behind it."""

    def __init__(self, dark, transparency=20):
        self.transparency = transparency
        self.colors = None
        super().__init__()
        self.dark = dark
        self.background = None
        self.background_key = None
        self.setMouseTracking(True)

    def hideEvent(self, event):
        self.background = None
        super().hideEvent(event)

    def paintEvent(self, event):
        # Transparent children redraw the gradients underneath them on every
        # spectrum and progress update. Keep one native-resolution background,
        # allocated only after resizing settles and capped at 16 MiB.
        ratio = self.devicePixelRatioF()
        key = self.size(), ratio, self.window().isMaximized(), self.transparency
        if self.background_key != key:
            self.background_key = key
            self.background = None
            self.cache_after = time.monotonic() + 0.12
        if self.background is None and time.monotonic() >= self.cache_after:
            size = self.size() * ratio
            if size.width() * size.height() <= 4 * 1024 * 1024:
                pixmap = QPixmap(size)
                if not pixmap.isNull():
                    pixmap.setDevicePixelRatio(ratio)
                    pixmap.fill(Qt.GlobalColor.transparent)
                    with QPainter(pixmap) as painter:
                        self.draw_background(painter)
                    self.background = pixmap
        with QPainter(self) as painter:
            if self.background is None:
                self.draw_background(painter)
            else:
                painter.drawPixmap(0, 0, self.background)

    def draw_background(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        radius = 0 if self.window().isMaximized() else 19
        path.addRoundedRect(r, radius, radius)
        base = QLinearGradient(0, 0, r.width() * 0.6, r.height())
        stops = (
            ["#272339", "#202133", "#13151f"] if self.dark else ["#ffeff1", "#f5f4ff", "#e1e9fa"]
        )
        if self.colors:
            frame, bg, _, _ = self.colors
            stops = [blend(bg, frame, 0.55), blend(bg, frame, 0.18), bg]
        for t, col in zip([0, 0.42, 1], stops):
            c = QColor(col)
            c.setAlpha(round(255 * (100 - self.transparency) / 100))
            base.setColorAt(t, c)
        p.fillPath(path, base)
        for x, y, size, color, opacity in [
            (0.13, 0.10, 0.46, "#ff7460", 54),
            (0.6, -0.22, 0.56, "#9b72ff", 65),
            (0.98, 0.28, 0.46, "#559bff", 56),
            (0.2, 1.3, 0.55, "#7353ff", 37),
        ]:
            grad = QRadialGradient(x * r.width(), y * r.height(), size * r.width())
            if self.colors:
                color = self.colors[3] if x < 0.5 else self.colors[0]
            c = QColor(color)
            c.setAlpha(
                round((opacity if self.dark else opacity // 2) * (100 - self.transparency) / 100)
            )
            grad.setColorAt(0, c)
            c.setAlpha(0)
            grad.setColorAt(1, c)
            p.fillPath(path, grad)
        p.setPen(QPen(QColor(255, 255, 255, 86 if self.dark else 209), 1))
        p.drawPath(path)

    def edge(self, pos):
        edges = Qt.Edge(0)
        if not self.window().isMaximized():
            if pos.x() < 7:
                edges |= Qt.Edge.LeftEdge
            if pos.x() > self.width() - 7:
                edges |= Qt.Edge.RightEdge
            if pos.y() < 7:
                edges |= Qt.Edge.TopEdge
            if pos.y() > self.height() - 7:
                edges |= Qt.Edge.BottomEdge
        return edges

    def mouseMoveEvent(self, event):
        e = self.edge(event.position())
        shape = Qt.CursorShape
        edge = Qt.Edge
        if e in (edge.LeftEdge | edge.TopEdge, edge.RightEdge | edge.BottomEdge):
            self.setCursor(shape.SizeFDiagCursor)
        elif e in (edge.LeftEdge | edge.BottomEdge, edge.RightEdge | edge.TopEdge):
            self.setCursor(shape.SizeBDiagCursor)
        elif e & (edge.LeftEdge | edge.RightEdge):
            self.setCursor(shape.SizeHorCursor)
        elif e:
            self.setCursor(shape.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, event):
        window = self.window()
        if event.button() == Qt.MouseButton.LeftButton:
            handle = window.windowHandle()
            edges = self.edge(event.position())
            if edges:
                handle.startSystemResize(edges)
            elif event.position().y() < window.caption.height():
                handle.startSystemMove()
        elif (
            event.button() == Qt.MouseButton.RightButton
            and event.position().y() < window.caption.height()
        ):
            window.window_menu(event.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.position().y() < self.window().caption.height()
            and not self.edge(event.position())
        ):
            self.window().zoom()


class CaptionButton(QPushButton):
    """Draw the window commands in device-independent pixels."""

    def __init__(self, symbol, action):
        super().__init__()
        self.symbol = symbol
        self.setFixedSize(44, 36)
        self.setObjectName("closeWindow" if symbol == "close" else "caption")
        self.clicked.connect(action)

    def describe(self, text):
        self.setToolTip(text)
        self.setAccessibleName(text)

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.translate(self.width() // 2, self.height() // 2)
            pen = self.palette().buttonText().color()
            if self.symbol == "close" and (self.underMouse() or self.isDown()):
                pen = QColor("white")
            p.setPen(QPen(pen, 1))
            if self.symbol == "close":
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.drawLine(-5, -5, 5, 5)
                p.drawLine(-5, 5, 5, -5)
            elif self.symbol == "minimize":
                p.drawLine(-5, 0, 5, 0)
            elif self.window().isMaximized():
                p.drawRect(-5, -3, 8, 8)
                p.drawLine(-3, -5, 5, -5)
                p.drawLine(-3, -5, -3, -3)
                p.drawLine(5, -5, 5, 3)
                p.drawLine(3, 3, 5, 3)
            else:
                p.drawRect(-5, -5, 10, 10)


class TrackModel(QAbstractTableModel):
    """Provide display data only for cells Qt asks for, preserving duplicate tracks."""

    def __init__(self, parent, headers, colors):
        super().__init__(parent)
        self.headers = headers
        self.set_colors(colors)
        self.indices = ()
        self.marker = 0
        self.primary = 1
        self.titles = {}
        self.requests = None

    def set_colors(self, colors):
        self.accent = QColor(colors["accent"])
        self.muted = QColor(colors["muted"])
        self.current_icon = icon("audio-lines", colors["accent"])
        self.missing_icon = icon("circle-help", colors["muted"])

    def replace(self, sources, indices, lookup, active, settings, unrated):
        self.beginResetModel()
        # A scanner may append rows before the next refresh. Snapshot the
        # ordering, and only look up metadata for cells Qt actually paints.
        self.sources = sources.copy()
        self.indices = indices
        self.lookup = lookup
        self.active = active
        self.settings = settings
        self.unrated = unrated
        self.endResetModel()

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.indices)

    def columnCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]
        return None

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.indices):
            return None
        col = index.column()
        i = self.indices[index.row()]
        src = self.sources[i]
        badge = ""
        if (
            role == Qt.ItemDataRole.DisplayRole
            and col == self.primary
            and self.requests
            and (number := self.requests.number(i))
        ):
            badge = f"[{number}]  "
        if FIELDS[col] == "rating":
            stars = self.settings["ratings"].get(src, 0)
            if role == Qt.ItemDataRole.DisplayRole:
                return badge + ("★" * stars if stars else "—")
            if role in (Qt.ItemDataRole.AccessibleTextRole, Qt.ItemDataRole.ToolTipRole):
                return f"{self.headers[col]} {stars}/5" if stars else self.unrated
        if FIELDS[col] in STATISTICS and role in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
            Qt.ItemDataRole.AccessibleTextRole,
        ):
            value = self.settings["statistics"].get(src, {}).get(FIELDS[col])
            if not value:
                return badge + "—"
            if FIELDS[col] in DATES:
                return badge + time.strftime("%Y-%m-%d %H:%M", time.localtime(value))
            return badge + str(value)
        info = self.lookup.get(src) or basic_info(src)
        if col == 1 and self.titles:
            entry = self.titles.get(str(i))
            if entry and entry[0] == src:
                info = {**info, "title": entry[1]}
        active = i == self.active or src == self.active
        if role == Qt.ItemDataRole.DecorationRole and col == self.marker:
            if info.get("missing"):
                return self.missing_icon
            if active:
                return self.current_icon
        if role == Qt.ItemDataRole.ForegroundRole:
            if active and col in (0, self.primary):
                return self.accent
            if col != self.primary:
                return self.muted
        if role == Qt.ItemDataRole.ToolTipRole and col == 1:
            if info.get("fmt") == "RADIO":
                return f"{info['title']}\n{src}"
            return src
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            if col == 0:
                return "" if active or info.get("missing") else str(i + 1)
            if col == 4:
                return badge + (clock(info["length"]) if info["length"] else "–:––")
            if col == 1 and self.settings.get("title_pattern"):
                from library_meta import format_title

                return badge + format_title(self.settings, src, info)
            value = field_value(info, FIELDS[col])
            if FIELDS[col] == "bitrate":
                value = f"{value} kbps" if value else ""
            return f"{badge}{value}" if badge else value
        return None

    def flags(self, index):
        flags = super().flags(index) | Qt.ItemFlag.ItemIsDropEnabled
        if index.isValid():
            flags |= Qt.ItemFlag.ItemIsDragEnabled
        return flags

    def supportedDropActions(self):
        return Qt.DropAction.MoveAction


class TrackTable(QTableView):
    """Keep the text and hit targets of fixed-height tracks together."""

    def __init__(self):
        super().__init__()
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().hide()
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerItem)

    def updateGeometries(self):
        super().updateGeometries()
        self.fit_rows()

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        if dy:
            self.fit_rows()

    def fit_rows(self):
        # Changing the section size while resizing can move a long list by
        # thousands of tracks. Leave Qt's scroll geometry intact. At the end
        # of the list Qt aligns the last row and the partial one is on top.
        view = self.viewport()
        header = self.verticalHeader()
        height = header.defaultSectionSize()
        if height <= 0 or view.height() <= height or view.height() % height == 0:
            view.clearMask()
            return
        top = -header.offset() % height
        bottom = (view.height() - top) % height
        mask = QRegion(view.rect().adjusted(0, top, 0, -bottom))
        if view.mask() != mask:
            view.setMask(mask)


class Playlist(TrackTable):
    dropped = pyqtSignal(int)

    def minimumSizeHint(self):
        size = super().minimumSizeHint()
        # Leave space for a complete row, even with both scroll bars visible.
        height = (
            self.horizontalHeader().sizeHint().height()
            + self.verticalHeader().defaultSectionSize()
            + self.horizontalScrollBar().sizeHint().height()
            + 2 * self.frameWidth()
        )
        size.setHeight(max(size.height(), height))
        return size

    def __init__(self, headers, colors):
        super().__init__()
        self.setModel(TrackModel(self, headers, colors))
        self.anchor = 1
        self.widths = {}
        self.setHorizontalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setDragDropMode(self.DragDropMode.InternalMove)
        self.setDragDropOverwriteMode(False)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def translate_headers(self, headers):
        model = self.model()
        model.headers = headers
        model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(headers) - 1)
        self.show_fields({FIELDS[i] for i in self.widths}, len(model.sources))

    def selectionChanged(self, selected, deselected):
        # With accessibility active Qt expands every cell of a change to
        # announce its first one. Keep the full ranges in the selection model,
        # send the same first cells to Qt, and repaint the visible rows.
        if all(
            not spans or (len(spans) == 1 and spans[0].height() <= 16)
            for spans in (selected, deselected)
        ):
            super().selectionChanged(selected, deselected)
            return

        def first(spans):
            if not spans:
                return spans
            index = QModelIndex(spans[0].topLeft())
            return QItemSelection(index, index)

        super().selectionChanged(first(selected), first(deselected))
        self.viewport().update()

    def show_fields(self, shown, count):
        self.anchor = next(i for i, key in enumerate(FIELDS) if i and key in shown)
        self.model().marker = 0 if "number" in shown else self.anchor
        self.model().primary = self.anchor
        widths = {}
        metrics = self.horizontalHeader().fontMetrics()
        for i, key in enumerate(FIELDS):
            if self.isColumnHidden(i) == (key in shown):
                self.setColumnHidden(i, key not in shown)
            if key in shown:
                minimum = 160 if key == "title" else 110 if key in ("artist", "album") else 82
                widths[i] = max(minimum, metrics.horizontalAdvance(self.model().headers[i]) + 26)
        if "number" in shown:
            width = self.fontMetrics().horizontalAdvance("8" * len(str(count))) + 20
            widths[0] = max(48, width)
        if "rating" in shown:
            index = FIELDS.index("rating")
            widths[index] = max(widths[index], self.fontMetrics().horizontalAdvance("★★★★★") + 32)
        for key in DATES & shown:
            index = FIELDS.index(key)
            widths[index] = max(
                widths[index], self.fontMetrics().horizontalAdvance("2000-09-30 20:30") + 30
            )
        self.widths = widths
        self.fit_fields()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_fields()

    def fit_fields(self):
        if not self.widths:
            return
        widths = self.widths
        # A compact library can still show the usual five fields at once.
        # Keep a readable minimum for each column before enabling scrolling.
        if self.viewport().width() < sum(widths.values()):
            factor = min(1.0, self.fontMetrics().height() / 18)
            widths = {
                i: max(
                    size if FIELDS[i] == "rating" or FIELDS[i] in DATES else round(size * factor),
                    self.horizontalHeader().fontMetrics().horizontalAdvance(self.model().headers[i])
                    + 20,
                )
                for i, size in widths.items()
            }
        free = max(0, self.viewport().width() - sum(widths.values()))
        flexible = [
            i
            for i in self.widths
            if FIELDS[i] in ("title", "artist", "album", "albumartist", "genre")
        ]
        # Give title twice the additional space. For many fields keep the
        # labels readable and let the view scroll horizontally.
        if 1 in flexible:
            flexible.append(1)
        if not flexible:
            flexible = [self.anchor]
        share, extra = divmod(free, len(flexible))
        for i, width in widths.items():
            width += share * flexible.count(i) + (extra if i == flexible[0] else 0)
            if self.columnWidth(i) != width:
                self.setColumnWidth(i, width)

    def row_index(self, row):
        return self.model().index(row, self.anchor)

    def dropEvent(self, event):
        if event.source() != self:
            event.ignore()
            return
        row = self.rowAt(int(event.position().y()))
        if row < 0:
            row = self.model().rowCount()
        elif event.position().y() > self.rowViewportPosition(row) + self.rowHeight(row) / 2:
            row += 1
        # The data source moves whole tracks. Prevent Qt removing the source cells again.
        event.ignore()
        self.dropped.emit(row)


class ClockLabel(QLabel):
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        self.clicked.emit()
