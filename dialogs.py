"""Player tools that stay open across tray visibility changes."""

from PyQt6 import sip
from PyQt6.QtCore import QEventLoop, QPoint, QSize, Qt
from PyQt6.QtWidgets import QApplication, QDialog, QLineEdit, QScrollArea, QWidget


class FormArea(QScrollArea):
    """Keep the form's natural size on a large display and scroll only the fields."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setFrameShape(self.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWidgetResizable(True)
        self.setWidget(QWidget())
        self.widget().setAutoFillBackground(False)
        self.viewport().setAutoFillBackground(False)
        QApplication.instance().focusChanged.connect(self.reveal_field)

    def reveal_field(self, previous, current):
        if current and self.isVisible() and self.widget().isAncestorOf(current):
            # Qt follows the input cursor for a line edit. Reserve enough
            # space above and below it for the complete field and focus ring.
            self.ensureWidgetVisible(current, 4, 6)
            if isinstance(current, QLineEdit):
                top = current.mapTo(self.viewport(), QPoint()).y()
                bottom = top + current.height()
                offset = min(0, top - 4) + max(0, bottom + 4 - self.viewport().height())
                if offset:
                    bar = self.verticalScrollBar()
                    bar.setValue(bar.value() + offset)

    def sizeHint(self):
        body = self.widget()
        return body.sizeHint() if body else super().sizeHint()


class PlayerDialog(QDialog):
    in_tray = False
    form = None

    def restore_from_tray(self):
        self.in_tray = False
        edit = self.focusWidget()
        if not isinstance(edit, QLineEdit):
            self.show()
            return
        # QDialog can give the field Tab focus on show, selecting the whole
        # query. Keep both ends so a backward selection stays backward.
        cursor = edit.cursorPosition()
        anchor = edit.selectionStart()
        if anchor == cursor:
            anchor = edit.selectionEnd()
        self.show()
        if anchor < 0:
            edit.setCursorPosition(cursor)
        else:
            edit.setSelection(anchor, cursor - anchor)

    def scrollable_fields(self):
        self.form = FormArea(self)
        self.layout().addWidget(self.form, 1)
        return self.form.widget()

    def work_area(self):
        screen = self.screen() if self.isVisible() else self.parentWidget().screen()
        return screen.availableGeometry()

    def fit_fields(self):
        self.ensurePolished()
        self.form.widget().layout().activate()
        self.form.updateGeometry()
        self.layout().activate()
        bounds = self.work_area()
        # Wayland may report the whole output, including the desktop panel.
        limit = bounds.size() - QSize(24, 72)
        size = self.sizeHint()
        if size.height() > limit.height():
            size.setWidth(size.width() + self.form.verticalScrollBar().sizeHint().width())
        if size.width() > limit.width():
            size.setHeight(size.height() + self.form.horizontalScrollBar().sizeHint().height())
        self.resize(size.boundedTo(limit))
        if self.isVisible() and QApplication.platformName() == "xcb":
            # Revealing the gain controls can push Save below the work area.
            frame = self.frameGeometry()
            x = max(bounds.left(), min(frame.left(), bounds.right() - frame.width() + 1))
            y = max(bounds.top(), min(frame.top(), bounds.bottom() - frame.height() + 1))
            if (x, y) != (frame.x(), frame.y()):
                self.move(x, y)

    def exec(self):
        # QDialog.exec() exits on *hide*, discarding a settings edit. Wait
        # for a decision instead, even if the whole player is hidden meanwhile.
        loop = QEventLoop()
        self.finished.connect(loop.quit)
        self.destroyed.connect(loop.quit)
        # XEmbed tray icons are separate Qt windows. Application modality
        # blocks their clicks even though the panel owns the surrounding UI.
        modality = Qt.WindowModality
        self.setWindowModality(
            modality.WindowModal
            if QApplication.platformName() == "xcb"
            else modality.ApplicationModal
        )
        if self.form is not None:
            self.fit_fields()
        self.show()
        if self.form is not None:
            # Qt 6.4 updates combo box font metrics during the first show.
            self.fit_fields()
        if self.isVisible():
            loop.exec()
        return self.DialogCode.Rejected if sip.isdeleted(self) else self.result()

    def done(self, result):
        self.in_tray = False
        super().done(result)
