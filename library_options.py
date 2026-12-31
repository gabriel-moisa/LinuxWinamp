"""Per-profile Library searches, history and display-title preferences."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from dialogs import PlayerDialog
from library_meta import EXAMPLE, MAX_PATTERN, TITLE_FIELDS, PatternError, title_text
from media import basic_info
from widgets import Elided


class LibraryOptions(PlayerDialog):
    def __init__(self, player):
        super().__init__(player)
        self.player = w = player
        t = w.t
        self.setWindowTitle(t("Library preferences"))
        self.setProperty("settingsFields", True)
        layout = QVBoxLayout(self)
        body = QVBoxLayout(self.scrollable_fields())
        self.remember = QCheckBox(t("Remember searches for each view"))
        self.remember.setChecked(w.s["remember_searches"])
        body.addWidget(self.remember)
        row = QHBoxLayout()
        label = t("Expire history after (days)")
        self.days = QSpinBox()
        self.days.setAccessibleName(label)
        self.days.setRange(0, 36500)
        self.days.setSpecialValueText(t("Off"))
        self.days.setValue(w.s["history_days"])
        row.addWidget(QLabel(label))
        row.addWidget(self.days)
        row.addStretch()
        body.addLayout(row)
        hint = QLabel(t("Only recent history expires. Ratings and play counts are kept."))
        hint.setWordWrap(True)
        body.addWidget(hint)
        body.addSpacing(10)
        body.addWidget(QLabel(t("Title format")))
        self.pattern = QLineEdit(w.s["title_pattern"])
        self.pattern.setAccessibleName(t("Title format"))
        self.pattern.setPlaceholderText(t("Built-in"))
        self.pattern.setMaxLength(MAX_PATTERN)
        self.pattern.setMinimumWidth(350)
        self.pattern.textChanged.connect(self.preview)
        body.addWidget(self.pattern)
        actions = QHBoxLayout()
        self.tokens = QComboBox()
        self.tokens.setAccessibleName(t("Insert field"))
        self.tokens.addItem(t("Insert field"))
        self.tokens.addItems([f"%{field}%" for field in TITLE_FIELDS])
        self.tokens.activated.connect(self.insert)
        actions.addWidget(self.tokens)
        actions.addStretch()
        for text, value in (("Example", EXAMPLE), ("Reset", "")):
            button = QPushButton(t(text))
            button.setObjectName("formAction")
            button.setAutoDefault(False)
            button.clicked.connect(lambda _, v=value: self.pattern.setText(v))
            actions.addWidget(button)
        body.addLayout(actions)
        tip = QLabel(
            t("Use brackets for optional fields. An empty title uses the filename.")
            + "\n"
            + EXAMPLE
            + "\n"
            + t("Literal brackets and percent sign")
            + "\n"
            + r"\[   \]   %%"
        )
        tip.setTextFormat(Qt.TextFormat.PlainText)
        tip.setWordWrap(True)
        body.addWidget(tip)
        body.addSpacing(10)
        self.src, self.info = self.sample()
        self.example = Elided("accent")
        self.empty = Elided("accent")
        for text, output in (("Preview", self.example), ("Without tags", self.empty)):
            body.addWidget(QLabel(t(text)))
            body.addWidget(output)
        body.addStretch()
        self.error = QLabel()
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        self.save = buttons.addButton(t("Save"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.save.setObjectName("primary")
        buttons.addButton(t("Cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.save.setDefault(True)
        self.preview()
        self.pattern.setFocus()

    def sample(self):
        w = self.player
        rows = w.collection()
        index = w.table.currentIndex().row()
        if 0 <= index < len(w.visible):
            i = w.visible[index]
            src = rows[i]
            info = w.lookup.get(src) or basic_info(src)
            if title := w.entry_override(i):
                info = {**info, "title": title}
            return src, info
        if w.src:
            return w.src, w.now_info()
        return "01 - Example.flac", {"artist": "LinxAmp", "title": "Example", "tracknumber": "01"}

    def insert(self, index):
        if index:
            self.pattern.insert(self.tokens.itemText(index))
            self.tokens.setCurrentIndex(0)
            self.pattern.setFocus()

    def preview(self):
        pattern = self.pattern.text()
        try:
            title = title_text(pattern, self.src, self.info)
        except PatternError as error:
            self.error.setText(
                self.player.t("Invalid title format at character") + f" {error.position}"
            )
            self.save.setEnabled(False)
            return
        self.error.clear()
        self.example.show_text(title)
        self.empty.show_text(title_text(pattern, "01 - Example.flac", {}))
        self.save.setEnabled(True)

    def accept(self):
        if not self.save.isEnabled():
            return
        w = self.player
        bar = w.library_bar
        w.s["remember_searches"] = self.remember.isChecked()
        if w.s["remember_searches"]:
            bar.remember_query(w.search.text())
        else:
            w.s["view_searches"].clear()
        w.s["history_days"] = self.days.value()
        if self.days.value():
            bar.expiry.start()
            bar.expire()
        else:
            bar.expiry.stop()
        w.s["title_pattern"] = self.pattern.text()
        w.dirty()
        w.show_track()
        w.refresh_background()
        super().accept()
