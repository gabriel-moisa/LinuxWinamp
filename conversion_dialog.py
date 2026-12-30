"""Review output filenames before converting an immutable snapshot of the selection."""

from collections import Counter
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHeaderView,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QStackedWidget,
    QTableView,
)

import batch_conversion as batch
from dialogs import FormArea, PlayerDialog
from tag_dialog import TagTask, button
from widgets import box, label

OUTCOMES = {
    "saved": "Converted",
    "skipped": "Skipped",
    "failed": "Failed",
    "cancelled": "Cancelled",
}
FORMATS = {"flac": "FLAC", "wav": "WAV", "mp3": "MP3", "m4a": "AAC (M4A)", "opus": "Opus"}


class ConversionRows(QAbstractTableModel):
    def __init__(self, dialog, rows):
        super().__init__(dialog)
        self.rows = rows
        self.t = dialog.t
        self.home_prefix = str(Path.home()) + "/"
        self.names = [self.t(key) for key in ("Filename", "Destination", "Status")]
        self.outcomes = []

    def rowCount(self, parent=None):
        return 0 if parent and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None):
        return 0 if parent and parent.isValid() else len(self.names)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole:
            return self.names[section] if orientation == Qt.Orientation.Horizontal else section + 1

    def summary(self, index, details=False):
        if index >= len(self.outcomes):
            return self.t(self.rows[index].error or "Ready")
        item = self.outcomes[index]
        messages = [self.t(OUTCOMES[item.status])]
        if item.error:
            messages.append(self.t(item.error))
        messages.extend(self.t(warning) for warning in item.warnings)
        if details and item.details:
            messages.append(item.details)
        return ("\n" if details else " · ").join(messages)

    def data(self, index, role):
        if not index.isValid() or role not in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
        ):
            return
        i = index.row()
        row = self.rows[i]
        tip = role == Qt.ItemDataRole.ToolTipRole
        if index.column() == 0:
            return row.src if tip else Path(row.src).name or row.src
        if index.column() == 1:
            if not tip and row.path.startswith(self.home_prefix):
                return "~/" + row.path[len(self.home_prefix) :]
            return row.path
        return self.summary(i, tip)


class ConversionDialog(PlayerDialog):
    """Keep the editor nonmodal so listening and queue editing remain available."""

    def __init__(self, window, tracks):
        super().__init__(window)
        self.w = window
        self.sources = tuple(tracks)
        self.t = t = window.t
        self.job = None
        self.model = None
        self.complete = False
        self.setProperty("settingsFields", True)
        self.setObjectName("batchConversion")
        self.setWindowTitle(t("Convert selection…").rstrip("…"))
        layout = box(self, True, 10, 16)
        title = box()
        badge = label()
        badge.setPixmap(window.windowIcon().pixmap(32, 32))
        title.addWidget(badge)
        self.heading = label(self.windowTitle(), "brand")
        title.addWidget(self.heading, 1)
        title.addWidget(label(f"{t('Files')}  {len(self.sources)}", "accent"))
        layout.addLayout(title)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.editor = FormArea(self)
        self.pages.addWidget(self.editor)
        self.make_editor()
        self.table = QTableView()
        self.table.setAccessibleName(t("Preview"))
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.pages.addWidget(self.table)
        self.details = QPlainTextEdit()
        self.details.setAccessibleName(t("Destination"))
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(96)
        layout.addWidget(self.details)
        self.progress = QProgressBar()
        self.progress.setAccessibleName(t("Convert"))
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status = label()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        footer = box()
        layout.addLayout(footer)
        self.back = button(t("Back"), self.edit)
        footer.addWidget(self.back)
        footer.addStretch()
        self.cancel = button(t("Cancel"), self.reject)
        footer.addWidget(self.cancel)
        self.next = button(t("Preview"), self.advance)
        self.next.setObjectName("primary")
        footer.addWidget(self.next)
        self.edit()
        bounds = self.work_area()
        self.resize(min(750, bounds.width() - 24), min(535, bounds.height() - 72))

    def make_editor(self):
        t = self.t
        fields = box(self.editor.widget(), True, 12, 3)
        profiles = box()
        self.preset = QComboBox()
        self.preset.setAccessibleName(t("Preset"))
        self.preset.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.preset.setMinimumContentsLength(8)
        profiles.addWidget(self.preset, 1)
        profiles.addWidget(button(t("Save preset"), self.save_profile))
        self.remove = button(t("Delete preset"), self.delete_profile)
        profiles.addWidget(self.remove)
        fields.addLayout(profiles)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        self.format, self.quality, self.rate, self.channels = (QComboBox() for _ in range(4))
        for i, (text, control) in enumerate(
            (
                ("Format", self.format),
                ("Bitrate", self.quality),
                ("Sample rate", self.rate),
                ("Channels", self.channels),
            )
        ):
            caption = label(t(text))
            if control is self.quality:
                self.quality_label = caption
            caption.setBuddy(control)
            grid.addWidget(caption, 3 * (i // 2), i % 2)
            grid.addWidget(control, 3 * (i // 2) + 1, i % 2)
        grid.setRowMinimumHeight(2, 5)
        fields.addLayout(grid)
        for key in batch.FORMATS:
            self.format.addItem(FORMATS[key], key)
        for i, text in enumerate(("Automatic", "Mono", "Stereo")):
            self.channels.addItem(t(text), i)
        self.format.currentIndexChanged.connect(self.format_changed)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(10)
        fields.addLayout(form)
        folder = box()
        self.folder = QLineEdit(str(Path.home() / "Music"))
        self.folder.setAccessibleName(t("Destination"))
        folder.addWidget(self.folder, 1)
        folder.addWidget(button(t("Change folder"), self.pick_folder))
        form.addRow(t("Destination"), folder)
        self.pattern = QComboBox()
        self.pattern.setEditable(True)
        self.pattern.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.pattern.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.pattern.addItems(
            [batch.DEFAULT_PATTERN, "{artist} - {title}", "{album}/{track} - {title}", "{filename}"]
        )
        self.pattern.lineEdit().setMaxLength(512)
        form.addRow(t("Filename pattern"), self.pattern)
        tokens = box(gap=5)
        for token in ("{artist}", "{album}", "{track}", "{title}", "{filename}"):
            control = button(token, lambda value=token: self.insert_token(value))
            tokens.addWidget(control)
        fields.addLayout(tokens)
        self.enqueue = QCheckBox(t("Add to queue"))
        fields.addWidget(self.enqueue)
        note = label(t("Existing files are skipped. Recheck ReplayGain after conversion."))
        note.setWordWrap(True)
        fields.addWidget(note)
        fields.addStretch()
        self.refresh_presets()
        self.preset.activated.connect(self.load_profile)
        self.load_profile()

    def insert_token(self, value):
        editor = self.pattern.lineEdit()
        editor.insert(value)
        editor.setFocus(Qt.FocusReason.OtherFocusReason)

    def format_changed(self):
        fmt = self.format.currentData()
        quality = batch.validate_profile({"format": fmt})["quality"]
        name = {"flac": "Compression level", "wav": "Bit depth"}.get(fmt, "Bitrate")
        self.quality_label.setText(self.t(name))
        self.quality.clear()
        for value in batch.QUALITIES[fmt]:
            unit = {"flac": "", "wav": " bit"}.get(fmt, " kbps")
            self.quality.addItem(str(value) + unit, value)
        self.quality.setCurrentIndex(self.quality.findData(quality))
        self.rate.clear()
        for hz in batch.RATES[fmt]:
            self.rate.addItem(f"{hz} Hz" if hz else self.t("Automatic"), hz)

    def refresh_presets(self, selected=""):
        self.preset.clear()
        self.preset.addItem(self.t("Default"), "")
        for name in sorted(self.w.s["conversion_profiles"], key=str.casefold):
            self.preset.addItem(name, name)
        self.preset.setCurrentIndex(self.preset.findData(selected))
        self.remove.setEnabled(bool(selected))

    def load_profile(self):
        name = self.preset.currentData()
        self.remove.setEnabled(bool(name))
        preset = self.w.s["conversion_profiles"].get(name, {})
        settings = preset.get("encoder", batch.DEFAULT_PROFILE)
        self.format.setCurrentIndex(self.format.findData(settings["format"]))
        self.format_changed()
        for field in ("quality", "channels", "rate"):
            control = getattr(self, field)
            control.setCurrentIndex(control.findData(settings[field]))
        self.pattern.setCurrentText(preset.get("pattern", batch.DEFAULT_PATTERN))

    def profile(self):
        values = {key: getattr(self, key).currentData() for key in batch.DEFAULT_PROFILE}
        return {
            "encoder": batch.validate_profile(values),
            "pattern": batch.validate_pattern(self.pattern.currentText()),
        }

    def save_profile(self):
        try:
            profile = self.profile()
        except ValueError as exc:
            self.status.setText(self.t(str(exc)))
            return
        name, ok = QInputDialog.getText(self, self.t("Save preset"), self.t("Name"))
        if not ok:
            return
        name = name.strip()
        if not name or not name.isprintable() or len(name) > 80:
            self.status.setText(self.t("Invalid name"))
            return
        profiles = self.w.s["conversion_profiles"]
        if name.casefold() in {key.casefold() for key in (*profiles, self.t("Default"))}:
            self.status.setText(self.t("Name already used"))
            return
        profiles[name] = profile
        self.w.dirty()
        self.refresh_presets(name)
        self.status.setText(self.t("Save preset") + " · " + name)

    def delete_profile(self):
        name = self.preset.currentData()
        if (
            not name
            or QMessageBox.question(
                self,
                self.t("Delete preset"),
                self.t("Delete preset") + "?",
                defaultButton=QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        del self.w.s["conversion_profiles"][name]
        self.w.dirty()
        self.refresh_presets()
        self.load_profile()
        self.status.clear()

    def pick_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.t("Change folder"), self.folder.text())
        if folder:
            self.folder.setText(folder)

    def edit(self):
        self.heading.setText(self.windowTitle())
        self.pages.setCurrentWidget(self.editor)
        self.details.hide()
        self.status.clear()
        self.back.hide()
        self.next.setText(self.t("Preview"))
        self.next.setEnabled(bool(self.sources))
        self.cancel.setText(self.t("Cancel"))

    def advance(self):
        if self.job or self.complete:
            return
        if self.pages.currentWidget() == self.editor:
            try:
                profile = self.profile()
            except ValueError as exc:
                self.status.setText(self.t(str(exc)))
                return
            root = self.folder.text()
            tracks = self.sources

            def scan(**kwargs):
                try:
                    return batch.preview(
                        tracks, root, profile["pattern"], profile["encoder"], **kwargs
                    ), ""
                except ValueError as exc:
                    return [], str(exc)

            job = TagTask(self, scan)
            job.progress.connect(self.scanned)
            self.scanned(0, len(tracks))
            self.start(job, self.review)
        else:
            job = batch.BatchConversion(self.model.rows, self)
            job.progress.connect(self.converting)
            job.result.connect(self.outcome)
            self.converting(0, 0)
            self.start(job, self.converted)

    def start(self, job, callback):
        self.job = job
        self.progress.show()
        self.next.setEnabled(False)
        self.editor.setEnabled(False)
        self.back.hide()
        self.cancel.setText(self.t("Cancel"))

        def finished():
            self.job = None
            if self.w.shutting_down:
                return
            self.progress.hide()
            self.cancel.setEnabled(True)
            self.editor.setEnabled(True)
            callback(job)

        job.finished.connect(finished)
        job.finished.connect(job.deleteLater)
        job.start()

    def scanned(self, done, total):
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.status.setText(f"{self.t('Scanning')}   {done}/{total}")

    def review(self, job):
        if job.cancelled:
            self.edit()
            return
        rows, error = job.result or ([], "Could not read tags")
        if error:
            self.edit()
            self.status.setText(self.t(error))
            return
        if self.model:
            self.model.deleteLater()
        self.model = ConversionRows(self, rows)
        self.heading.setText(self.t("Preview"))
        self.pages.setCurrentWidget(self.table)
        self.table.setModel(self.model)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.resizeSection(0, 165)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.resizeSection(2, 180)
        self.table.selectionModel().currentRowChanged.connect(self.show_details)
        self.table.selectRow(0)
        self.details.show()
        ready = sum(not row.error for row in rows)
        self.status.setText(f"{self.t('Ready')}   {ready}/{len(rows)}")
        self.next.setText(self.t("Convert"))
        self.next.setEnabled(bool(ready))
        self.back.show()

    def show_details(self, index):
        if index.isValid():
            i = index.row()
            row = self.model.rows[i]
            self.details.setPlainText(
                "\n".join(filter(None, [row.src, row.path, self.model.summary(i, True)]))
            )

    def converting(self, i, percent):
        total = len(self.model.rows)
        self.progress.setRange(0, 100 * total)
        self.progress.setValue(100 * i + percent)
        self.status.setText(f"{self.t('Convert')}   {i + 1}/{total}   ·   {percent}%")

    def outcome(self, item):
        i = len(self.model.outcomes)
        self.model.outcomes.append(item)
        cell = self.model.index(i, 2)
        self.model.dataChanged.emit(cell, cell)
        if self.table.currentIndex().row() == i:
            self.show_details(cell)

    def converted(self, job):
        self.complete = True
        self.heading.setText(self.windowTitle())
        self.next.hide()
        self.cancel.setText(self.t("Close"))
        counts = Counter(item.status for item in job.results)
        self.status.setText(
            "    ·    ".join(
                f"{self.t(text)}   {counts[key]}" for key, text in OUTCOMES.items() if counts[key]
            )
        )
        if self.enqueue.isChecked():
            saved = [item.path for item in job.results if item.status == "saved"]
            if saved:
                self.w.add(saved)

    def cancel_job(self):
        if isinstance(self.job, TagTask):
            self.job.cancelled = True
            self.job.requestInterruption()
        elif self.job:
            self.job.cancel()

    def reject(self):
        if self.job:
            self.cancel.setEnabled(False)
            self.cancel_job()
        else:
            super().reject()

    def shutdown(self):
        if self.job:
            self.cancel_job()
            self.job.wait()
