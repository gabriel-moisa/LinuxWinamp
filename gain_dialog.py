"""Review measured ReplayGain values and approve files before writing tags."""

from collections import Counter
from functools import partial
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, Qt, QThread
from PyQt6.QtWidgets import QHeaderView, QTableView

import gain_scan
from dialogs import PlayerDialog
from tag_dialog import STATUS, TagTask, button
from widgets import Elided, box, label


class GainTable(QTableView):
    """Make the entire filename cell toggle approval, once and only on release."""

    pressed_file = None

    def mousePressEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        if (
            event.button() == Qt.MouseButton.LeftButton
            and index.column() == 0
            and index.flags() & Qt.ItemFlag.ItemIsUserCheckable
        ):
            self.pressed_file = index
            self.setCurrentIndex(index)
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.pressed_file is not None:
            index, self.pressed_file = self.pressed_file, None
            if self.indexAt(event.position().toPoint()) == index:
                role = Qt.ItemDataRole.CheckStateRole
                state = Qt.CheckState
                checked = index.data(role) == state.Checked
                self.model().setData(index, state.Unchecked if checked else state.Checked, role)
            return
        super().mouseReleaseEvent(event)


class GainModel(QAbstractTableModel):
    def __init__(self, dialog):
        super().__init__(dialog)
        self.t = dialog.t
        self.rows = []
        self.checked = set()
        self.results = {}
        self.headers = ["Filename", "Album", "Track gain", "Track peak"]
        if dialog.album:
            self.headers.extend(["Album gain", "Album peak"])
        self.headers.append("Status")

    def rowCount(self, parent):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role):
        if (
            role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole)
            and orientation == Qt.Orientation.Horizontal
        ):
            return self.t(self.headers[section])

    def selectable(self, row):
        return not self.results and not self.rows[row].error

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and index.column() == 0 and self.selectable(index.row()):
            flags |= Qt.ItemFlag.ItemIsUserCheckable
        elif index.isValid() and index.column() == 0 and not self.results:
            flags &= ~Qt.ItemFlag.ItemIsEnabled
        return flags

    def data(self, index, role):
        if not index.isValid():
            return
        i, column = index.row(), index.column()
        row = self.rows[i]
        if role == Qt.ItemDataRole.CheckStateRole and column == 0 and not self.results:
            return Qt.CheckState.Checked if i in self.checked else Qt.CheckState.Unchecked
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return
        if column == 0:
            return row.src if role == Qt.ItemDataRole.ToolTipRole else Path(row.src).name
        if column == 1:
            if row.album:
                return " — ".join(filter(None, (row.artist, row.album)))
            return str(Path(row.src).parent)
        if column == len(self.headers) - 1:
            result = self.results.get(row.src)
            if result:
                return self.t(result.error or STATUS[result.status])
            return self.t(row.error or ("Skipped" if self.results else "Ready"))
        value = (row.track_gain, row.track_peak, row.album_gain, row.album_peak)[column - 2]
        if value is not None:
            return f"{value:+.2f} dB" if column % 2 == 0 else f"{value:.6f}"

    def setData(self, index, value, role):
        if (
            role != Qt.ItemDataRole.CheckStateRole
            or not index.isValid()
            or index.column()
            or not self.selectable(index.row())
        ):
            return False
        if Qt.CheckState(value) == Qt.CheckState.Checked:
            self.checked.add(index.row())
        else:
            self.checked.discard(index.row())
        self.dataChanged.emit(index, index)
        return True

    def check(self, checked, group=None):
        for i, row in enumerate(self.rows):
            if self.selectable(i) and (group is None or group == row.group):
                if checked:
                    self.checked.add(i)
                else:
                    self.checked.discard(i)
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 0))


class GainDialog(PlayerDialog):
    def __init__(self, window, sources, album=False):
        super().__init__(window)
        self.w = window
        self.t = t = window.t
        self.album = album
        self.setObjectName("gainDialog")
        self.job = None
        self.setWindowTitle(t("Scan ReplayGain"))
        layout = box(self, True, 10, 14)
        layout.addWidget(label(t("Album gain" if album else "Track gain") + " · −18 LUFS", "brand"))
        self.note = label(t("Select the files to update. No audio is changed."))
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.table = GainTable()
        self.table.setObjectName("gainReview")
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.model = GainModel(self)
        self.table.setModel(self.model)
        self.model.dataChanged.connect(self.update_count)
        self.table.selectionModel().currentRowChanged.connect(self.show_details)
        self.table.ensurePolished()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        bounds = self.work_area()
        narrow = album and bounds.width() < 1000
        for i, key in enumerate(self.model.headers):
            minimum = {"Filename": 220, "Album": 150, "Status": 154}.get(key, 88)
            self.table.setColumnWidth(i, max(minimum, header.sectionSizeHint(i) + 6))
        if narrow:
            self.table.hideColumn(1)
        width = min(header.length() + 55, bounds.width() - 24)
        header.setMinimumSectionSize(75)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        self.details = Elided("artist")
        layout.addWidget(self.details)
        options = box(gap=6)
        layout.addLayout(options)
        self.options = [
            button(t("Select all"), partial(self.model.check, True)),
            button(t("Clear"), partial(self.model.check, False)),
        ]
        if album:
            self.options.extend(
                [
                    button(t("Check album"), partial(self.check_album, True)),
                    button(t("Uncheck album"), partial(self.check_album, False)),
                ]
            )
        for control in self.options:
            options.addWidget(control)
        options.addStretch()
        self.status = label()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = box(gap=6)
        layout.addLayout(actions)
        self.cancel = button(t("Cancel"), self.reject)
        self.save = button(t("Save checked files"), self.approve)
        self.save.setObjectName("primary")
        actions.addStretch()
        actions.addWidget(self.cancel)
        actions.addWidget(self.save)
        self.resize(width, min(480, bounds.height() - 72))
        self.start(partial(gain_scan.scan, tuple(sources), album=album), "Scanning")

    def show_details(self, current):
        if not current.isValid():
            return
        row = self.model.rows[current.row()]
        album = self.model.index(current.row(), 1).data()
        status = self.model.index(current.row(), len(self.model.headers) - 1).data()
        self.details.show_text(f"{Path(row.src).name}   ·   {album}   ·   {status}")
        self.details.setToolTip(row.src)

    def check_album(self, checked):
        current = self.table.currentIndex()
        if current.isValid():
            self.model.check(checked, self.model.rows[current.row()].group)

    def update_count(self):
        count = len(self.model.checked)
        self.save.setEnabled(bool(count) and not self.job)
        self.status.setText(f"{self.t('Files')}  {count} / {len(self.model.rows)}")

    def approve(self):
        if self.job or not self.model.checked or self.model.results:
            return
        approved = [self.model.rows[i] for i in sorted(self.model.checked)]
        self.start(partial(gain_scan.save, approved), "Saving")

    def start(self, work, title):
        self.table.setEnabled(False)
        self.save.setEnabled(False)
        self.status.setText(self.t(title) + " …")
        for control in self.options:
            control.setEnabled(False)
        job = self.job = TagTask(self.w, work)
        self.w.workers.append(job)

        def finish():
            self.w.workers.remove(job)
            self.job = None
            if self.w.shutting_down:
                return
            self.table.setEnabled(True)
            self.cancel.setEnabled(True)
            if job.result is None:
                self.w.error(
                    self.t("Analysis failed" if title == "Scanning" else "Could not save tags")
                )
                self.reject()
            elif title == "Saving":
                self.saved(job.result)
            elif job.cancelled:
                self.reject()
            else:
                self.loaded(job.result)

        job.progress.connect(lambda n, total: self.status.setText(f"{self.t(title)}   {n}/{total}"))
        job.finished.connect(finish)
        job.finished.connect(job.deleteLater)
        job.start(QThread.Priority.LowPriority)

    def loaded(self, rows):
        self.model.beginResetModel()
        self.model.rows = rows
        self.model.endResetModel()
        if any(Path(row.src).suffix.lower() == ".opus" for row in rows):
            self.note.setText(self.note.text() + " " + self.t("Opus stores R128 gains only."))
        if rows:
            self.table.selectRow(0)
        for control in self.options:
            control.setEnabled(bool(rows))
        self.update_count()
        if not any(not row.error for row in rows):
            self.cancel.setText(self.t("Close"))
            if rows and rows[0].error:
                self.status.setText(self.t(rows[0].error))

    def saved(self, results):
        self.model.beginResetModel()
        self.model.results = {r.src: r for r in results}
        self.model.checked.clear()
        self.model.endResetModel()
        self.table.selectRow(0)
        counts = Counter(r.status for r in results)
        self.status.setText(
            "   ·   ".join(f"{self.t(STATUS[key])}  {n}" for key, n in counts.items())
        )
        self.save.hide()
        self.cancel.setText(self.t("Close"))
        for control in self.options:
            control.hide()
        self.w.files_updated(
            {src: r.info for r in results if r.status == "saved" for src in (r.src, *r.aliases)}
        )

    def reject(self):
        if self.job:
            self.job.cancelled = True
            self.job.requestInterruption()
            self.cancel.setEnabled(False)
        else:
            super().reject()
