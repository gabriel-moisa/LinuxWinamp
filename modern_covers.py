"""Local artwork shared by Modern Silver's Library and Album Art window."""

from collections import OrderedDict
from time import monotonic

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)

from themes import blend
from widgets import ArtworkRequest


class _Covers(QObject):
    """Keep the worker pool and its shutdown owned by the player."""

    ready = pyqtSignal(object, QPixmap)

    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.cache = OrderedDict()
        self.pending = {}

    def cached(self, src, tags):
        entry = self.cache.get(src)
        if entry:
            previous, deadline, pixmap = entry
            if previous is tags and monotonic() < deadline:
                self.cache.move_to_end(src)
                return pixmap
            del self.cache[src]
        art = self.w.art
        if src == self.w.src and art.request and art.request.src == src and not art.art.isNull():
            return art.art
        return None

    def start(self, src, tags):
        job = self.pending.get(src)
        if job and job.tags is tags:
            job.users += 1
            return job
        if job:
            job.cancelled = True
        job = ArtworkRequest(src, False)
        job.tags = tags
        job.users = 1
        self.pending[src] = job
        job.ready.connect(self.finish)
        # A playing track takes priority over an artwork preview.
        self.w.art_pool.start(job.run, -1)
        return job

    def release(self, job):
        # Skip obsolete queued reads without cancelling an image that is
        # still needed by the other view.
        job.users -= 1
        if not job.users and self.pending.get(job.src) is job:
            job.cancelled = True
            del self.pending[job.src]

    def finish(self, image, preview):
        job = self.sender()
        if not job or self.pending.get(job.src) is not job or self.w.shutting_down:
            return
        del self.pending[job.src]
        pixmap = QPixmap.fromImage(image)
        # Each decoded preview is at most 512 square. Bound both RAM and
        # negative lookups so a newly added folder image can be discovered.
        deadline = monotonic() + (5 if pixmap.isNull() else 60)
        self.cache[job.src] = (job.tags, deadline, pixmap)
        if len(self.cache) > 16:
            self.cache.popitem(last=False)
        self.ready.emit(job, pixmap)


class Preview(QObject):
    """Debounce key repeats and publish only the current track's image."""

    def __init__(self, w, widget):
        super().__init__(widget)
        self.w = w
        if not hasattr(w, "modern_covers"):
            w.modern_covers = _Covers(w)
        self.store = w.modern_covers
        self.store.ready.connect(self.receive)
        self.source = self.tags = self.job = None
        self.pixmap = QPixmap()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.request)

    def select(self, src):
        tags = self.w.lookup.data.get(src)
        if self.source == src and self.tags is tags and not (self.job and self.job.cancelled):
            return
        self.timer.stop()
        if self.job:
            self.store.release(self.job)
        self.source, self.tags, self.job = src, tags, None
        self.pixmap = QPixmap()
        # Indexed files use absolute local paths. Never submit radio URLs,
        # URI schemes, or an empty selection to the metadata reader.
        if src and src.startswith("/") and not self.w.shutting_down:
            pixmap = self.store.cached(src, tags)
            if pixmap is None:
                self.timer.start(70)
            else:
                self.pixmap = pixmap
        self.parent().update()

    def request(self):
        if self.w.shutting_down:
            return
        pixmap = self.store.cached(self.source, self.tags)
        if pixmap is None:
            self.job = self.store.start(self.source, self.tags)
        else:
            self.pixmap = pixmap
            self.parent().update()

    def receive(self, job, pixmap):
        if self.job is job:
            self.job = None
            self.pixmap = pixmap
            self.parent().update()


def paint(p, rect, pixmap, colors):
    """Letterbox real art and use a silver bolt in an empty sleeve."""
    bg = colors[1] if colors else "#1c3d7d"
    p.save()
    p.setClipRect(rect)
    if not pixmap.isNull():
        p.fillRect(rect, QColor(blend(bg, "#000000", 0.6)))
        area = QRectF(rect)
        area.setSize(
            QRectF(pixmap.rect()).size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        )
        area.moveCenter(QRectF(rect).center())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(area, pixmap, QRectF(pixmap.rect()))
    else:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(rect)
        light = QRadialGradient(box.center(), max(box.width(), box.height()) * 0.68)
        light.setColorAt(0, QColor(blend(bg, "#c8d6ed", 0.39)))
        light.setColorAt(1, QColor(blend(bg, "#060e23", 0.65)))
        p.fillRect(box, light)
        p.translate(box.center())
        scale = min(box.width(), box.height()) / 80
        p.scale(scale, scale)
        p.rotate(-10)
        outline = QPolygonF(
            [
                QPointF(x, y)
                for x, y in (
                    (18, -25),
                    (-22, 0),
                    (-8, 3),
                    (-20, 25),
                    (22, -2),
                    (8, -5),
                )
            ]
        )
        p.setPen(
            QPen(
                QColor("#09142a"),
                4,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        p.drawPolygon(outline)
        metal = QLinearGradient(-8, -22, 8, 21)
        for at, tone in (
            (0, "#ecf1f8"),
            (0.42, "#8292a8"),
            (0.48, "#425371"),
            (0.51, "#c6cede"),
            (1, "#76859b"),
        ):
            metal.setColorAt(at, QColor(tone))
        p.setBrush(metal)
        p.setPen(QPen(QColor("#dce4ef"), 0.8))
        p.drawPolygon(outline)
    p.restore()
