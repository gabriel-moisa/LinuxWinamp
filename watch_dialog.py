"""Watch management and review of missing local library entries."""

from PyQt6.QtCore import QStringListModel, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dialogs import PlayerDialog
from playlists import music_location


class Paths(QStringListModel):
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.ToolTipRole:
            role = Qt.ItemDataRole.DisplayRole
        return super().data(index, role)


def path_list(title):
    result = QListView()
    result.setModel(Paths(result))
    result.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    result.setAccessibleName(title)
    result.setTextElideMode(Qt.TextElideMode.ElideMiddle)
    result.setMinimumSize(360, 82)
    result.setMaximumHeight(130)
    return result


def button(text, callback):
    item = QPushButton(text)
    item.setObjectName("formAction")
    item.setAutoDefault(False)
    item.clicked.connect(lambda: callback())
    return item


class WatchDialog(PlayerDialog):
    def __init__(self, player):
        super().__init__(player)
        self.player = player
        self.watch = watch = player.watcher
        t = player.t
        self.setWindowTitle(t("Watched folders"))
        self.setObjectName("watchFolders")
        self.setProperty("settingsFields", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        body = QVBoxLayout(self.scrollable_fields())
        body.setContentsMargins(0, 0, 0, 0)
        self.folders = path_list(t("Watched folders"))
        self.folders.selectionModel().currentChanged.connect(self.update_buttons)
        body.addWidget(self.folders)
        self.add = button(t("Add"), self.pick)
        self.edit = button(t("Change folder"), lambda: self.pick(self.current()))
        self.remove = button(t("Stop watching"), self.stop_watching)
        row = QHBoxLayout()
        for btn in (self.add, self.edit, self.remove):
            row.addWidget(btn)
        body.addLayout(row)
        self.startup = QCheckBox(t("Rescan on startup"))
        self.startup.setChecked(player.s["watch_startup"])
        self.startup.toggled.connect(self.preferences)
        body.addWidget(self.startup)
        row = QHBoxLayout()
        self.minutes = QSpinBox()
        self.minutes.setRange(0, 1440)
        self.minutes.setSpecialValueText(t("Off"))
        self.minutes.setValue(player.s["watch_minutes"])
        self.minutes.setAccessibleName(t("Rescan interval (minutes)"))
        self.minutes.valueChanged.connect(self.preferences)
        row.addWidget(QLabel(t("Rescan interval (minutes)")))
        row.addStretch()
        row.addWidget(self.minutes)
        body.addLayout(row)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.status)
        self.review = QWidget()
        review = QVBoxLayout(self.review)
        review.setContentsMargins(0, 0, 0, 0)
        note = QLabel(t("Review missing files") + " · " + t("Files and playlists stay intact."))
        note.setWordWrap(True)
        review.addWidget(note)
        self.paths = path_list(t("Review missing files"))
        self.paths.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.paths.selectionModel().selectionChanged.connect(self.update_buttons)
        review.addWidget(self.paths)
        self.select_all = button(t("Select all"), self.paths.selectAll)
        self.forget = button(t("Remove from library"), self.approve)
        row = QHBoxLayout()
        row.addWidget(self.select_all)
        row.addStretch()
        row.addWidget(self.forget)
        review.addLayout(row)
        body.addWidget(self.review)
        self.last_missing = None
        foot = QHBoxLayout()
        self.scan = button(t("Rescan now"), watch.request)
        self.cancel = button(t("Cancel scan"), watch.cancel)
        self.close_button = button(t("Close"), self.accept)
        foot.addWidget(self.scan)
        foot.addWidget(self.cancel)
        foot.addStretch()
        foot.addWidget(self.close_button)
        layout.addLayout(foot)
        watch.changed.connect(self.update_status)
        self.update_status()

    def current(self):
        return self.folders.currentIndex().data()

    def update_buttons(self):
        idle = not self.watch.busy
        self.add.setEnabled(idle)
        self.edit.setEnabled(idle and bool(self.current()))
        self.remove.setEnabled(idle and bool(self.current()))
        self.forget.setEnabled(idle and self.paths.selectionModel().hasSelection())
        self.scan.setVisible(idle)
        self.cancel.setVisible(not idle)
        self.scan.setEnabled(idle and bool(self.watch.roots))
        self.cancel.setEnabled(not idle)

    def preferences(self):
        self.watch.preferences(self.startup.isChecked(), self.minutes.value())

    def update_status(self):
        watch = self.watch
        roots = list(watch.roots)
        if self.folders.model().stringList() != roots:
            self.folders.model().setStringList(roots)
            if roots:
                self.folders.setCurrentIndex(self.folders.model().index(len(roots) - 1))
        if self.last_missing is not watch.missing:
            self.last_missing = watch.missing
            self.paths.model().setStringList(watch.missing)
            self.review.setVisible(bool(watch.missing))
        self.status.setText(" · ".join(filter(None, (self.player.t(watch.status), watch.detail))))
        self.status.setVisible(bool(watch.status))
        self.update_buttons()
        if self.isVisible():
            self.fit_fields()

    def pick(self, old=None):
        t = self.player.t
        result = QFileDialog.getExistingDirectory(self, t("Folder"), old or music_location())
        if not result:
            return
        try:
            if not self.watch.configure(old, result):
                self.status.setText(t("Folder already watched"))
                self.status.show()
        except (OSError, ValueError) as error:
            self.status.setText(t("Folder unavailable") + " · " + str(error))
            self.status.show()
        self.fit_fields()

    def stop_watching(self):
        if self.current():
            self.watch.configure(self.current(), None)

    def approve(self):
        paths = {i.data() for i in self.paths.selectionModel().selectedRows()}
        if not paths or self.watch.busy:
            return
        t = self.player.t
        self.watch.reviewing = True
        try:
            answer = QMessageBox.question(
                self,
                t("Remove from library"),
                f"{t('Remove from library')} · {len(paths)}?\n{t('Files and playlists stay intact.')}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
        finally:
            self.watch.reviewing = False
        if answer == QMessageBox.StandardButton.Yes:
            self.watch.request(paths)
