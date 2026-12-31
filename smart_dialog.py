"""Keyboard-accessible editor for two levels of Smart View rules."""

from PyQt6.QtCore import QSignalBlocker, Qt, QTimer
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import smart
from columns import DATES
from dialogs import PlayerDialog


def selector(t, label, options, value):
    combo = QComboBox()
    combo.setAccessibleName(t(label))
    combo.setToolTip(t(label))
    combo.setMaxVisibleItems(12)
    for key, word in options.items():
        combo.addItem(t(word), key)
    combo.setCurrentIndex(list(options).index(value))
    return combo


def action(title, callback, *, remove=False):
    button = QPushButton("×" if remove else title)
    button.setObjectName("formAction")
    button.setAutoDefault(False)
    button.setAccessibleName(title)
    button.setToolTip(title)
    button.clicked.connect(lambda: callback())
    return button


def horizontal(parent):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(0, 0, 0, 0)
    return layout


class RuleRow(QWidget):
    def __init__(self, owner, initial):
        super().__init__()
        self.t = t = owner.editor.player.t
        layout = horizontal(self)
        self.negate = QCheckBox(t("Not"))
        self.negate.setChecked(initial["negate"])
        self.field = selector(t, "Field", smart.FIELDS, initial["field"])
        self.op = QComboBox()
        self.op.setAccessibleName(t("Condition"))
        self.op.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.value = QLineEdit(initial["value"])
        self.value.setMaxLength(smart.MAX_TEXT)
        self.value.setMinimumWidth(128)
        self.value.setAccessibleName(t("Value"))
        self.remove = action(t("Remove rule"), lambda: owner.drop(self), remove=True)
        for widget in (self.negate, self.field, self.op, self.value, self.remove):
            layout.addWidget(widget, int(widget is self.value))
        self.operators(initial["op"])
        self.field.currentIndexChanged.connect(lambda: self.operators(self.op.currentData()))
        self.op.currentIndexChanged.connect(self.hint)

    def operators(self, current):
        choices = smart.operations(self.field.currentData())
        with QSignalBlocker(self.op):
            self.op.clear()
            for key, word in choices.items():
                self.op.addItem(self.t(word), key)
            self.op.setCurrentIndex(list(choices).index(current) if current in choices else 0)
        self.hint()

    def hint(self):
        field, op = self.field.currentData(), self.op.currentData()
        needs_value = op not in ("empty", "yes", "no")
        self.value.setEnabled(needs_value)
        if not needs_value:
            self.value.clear()
        if op in ("within", "older"):
            example = "30"
        elif field in DATES:
            example = "2026-03-15"
        elif field == "length":
            example = "4:30"
        elif field == "rating":
            example = "0 – 5"
        elif field == "year":
            example = "2026"
        elif field == "filesize":
            example = "10 MiB"
        elif field == "codec":
            example = "FLAC"
        elif field in smart.NUMBERS:
            example = "10"
        else:
            example = self.t("Value")
        self.value.setPlaceholderText(example if needs_value else "")
        self.value.setToolTip(example)

    def read(self):
        field, op = self.field.currentData(), self.op.currentData()
        value = self.value.text().strip() if op not in ("empty", "yes", "no") else ""
        smart.argument(field, op, value)
        return smart.rule(field, op, value, self.negate.isChecked())


class RuleGroup(QFrame):
    def __init__(self, editor, initial):
        super().__init__()
        self.editor = editor
        self.setObjectName("card")
        t = editor.player.t
        layout = QVBoxLayout(self)
        head = QHBoxLayout()
        self.mode = selector(t, "Rules", smart.MODES, initial["mode"])
        self.negate = QCheckBox(t("Not"))
        self.negate.setAccessibleName(t("Exclude group"))
        self.negate.setToolTip(t("Exclude group"))
        self.negate.setChecked(initial["negate"])
        self.add = action(t("Add rule"), self.append)
        self.remove = action(t("Remove group"), lambda: editor.drop(self), remove=True)
        head.addWidget(self.negate)
        head.addWidget(self.mode)
        head.addStretch()
        head.addWidget(self.add)
        head.addWidget(self.remove)
        layout.addLayout(head)
        self.rows = []
        for row in initial["rules"]:
            self.append(row)

    def append(self, item=None):
        row = RuleRow(self, item or smart.rule())
        self.rows.append(row)
        self.layout().addWidget(row)
        self.update_actions()
        if item is None:
            self.editor.reveal(row.field)

    def drop(self, row):
        if len(self.rows) <= 1:
            return
        self.rows.remove(row)
        self.layout().removeWidget(row)
        row.hide()
        row.deleteLater()
        self.update_actions()
        self.editor.reveal(self.add)

    def update_actions(self):
        self.add.setEnabled(len(self.rows) < smart.MAX_RULES)
        for row in self.rows:
            row.remove.setVisible(len(self.rows) > 1)


class SmartEditor(PlayerDialog):
    def __init__(self, player, name, spec):
        super().__init__(player)
        self.player = player
        self.original = name
        t = player.t
        self.setWindowTitle(t("Edit Smart View" if name else "New Smart View"))
        self.setObjectName("smartEditor")
        self.setProperty("settingsFields", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        body = QVBoxLayout(self.scrollable_fields())
        body.setContentsMargins(0, 0, 0, 0)
        self.name = QLineEdit(name)
        self.name.setAccessibleName(t("Name"))
        self.name.setPlaceholderText(t("Name"))
        self.name.setMaxLength(smart.MAX_NAME)
        self.media = selector(t, "All media", smart.MEDIA, spec["media"])
        self.sort = selector(t, "Sort", {"": "Library order", **smart.FIELDS}, spec["sort"])
        self.desc = QCheckBox(t("Descending"))
        self.desc.setChecked(spec["descending"])
        self.sort.currentIndexChanged.connect(lambda index: self.desc.setEnabled(index > 0))
        self.desc.setEnabled(bool(spec["sort"]))
        for widgets in (
            (QLabel(t("Name")), self.name, self.media),
            (QLabel(t("Sort")), self.sort, self.desc),
        ):
            row = QHBoxLayout()
            for widget in widgets:
                row.addWidget(widget, int(widget in (self.name, self.sort)))
            body.addLayout(row)
        head = QHBoxLayout()
        self.mode = selector(t, "Groups", smart.MODES, spec["mode"])
        self.add = action(t("Add group"), self.append)
        head.addWidget(QLabel(t("Groups")))
        head.addWidget(self.mode)
        head.addStretch()
        head.addWidget(self.add)
        body.addLayout(head)
        self.group_layout = QVBoxLayout()
        body.addLayout(self.group_layout)
        body.addStretch()
        self.groups = []
        for group in spec["groups"]:
            self.append(group)
        self.error = QLabel()
        self.error.setObjectName("accent")
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(self)
        self.save = buttons.addButton(t("Save"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.save.setObjectName("primary")
        self.cancel = buttons.addButton(t("Cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # Set the default after both buttons belong to the dialog. Reparenting
        # the box can otherwise leave Enter bound to Cancel.
        self.save.setDefault(True)
        self.name.setFocus()
        self.name.selectAll()

    def reveal(self, widget):
        self.fit_fields()
        widget.setFocus()
        QTimer.singleShot(0, self.show_focus)

    def show_focus(self):
        if self.isVisible() and self.focusWidget():
            self.form.ensureWidgetVisible(self.focusWidget(), 4, 6)

    def append(self, item=None):
        part = RuleGroup(self, item or smart.group(smart.rule()))
        self.group_layout.addWidget(part)
        self.groups.append(part)
        self.update_actions()
        if item is None:
            self.reveal(part.rows[0].field)

    def drop(self, part):
        if len(self.groups) <= 1:
            return
        self.groups.remove(part)
        self.group_layout.removeWidget(part)
        part.hide()
        part.deleteLater()
        self.update_actions()
        self.reveal(self.add)

    def update_actions(self):
        self.add.setEnabled(len(self.groups) < smart.MAX_GROUPS)
        for part in self.groups:
            part.remove.setVisible(len(self.groups) > 1)
        self.mode.setEnabled(len(self.groups) > 1)

    def invalid(self, widget, warning):
        self.error.setText(warning)
        self.error.show()
        self.reveal(widget)
        widget.selectAll()

    def accept(self):
        t = self.player.t
        name = self.name.text().strip()
        if not smart.valid_text(name, smart.MAX_NAME):
            return self.invalid(self.name, t("Name") + " · " + t("Invalid value"))
        if any(
            key != self.original and name.casefold() == key.casefold()
            for key in self.player.s["smart_views"]
        ):
            return self.invalid(self.name, t("Name already used"))
        groups = []
        for part in self.groups:
            rules = []
            for row in part.rows:
                try:
                    rules.append(row.read())
                except ValueError:
                    hint = row.value.placeholderText()
                    return self.invalid(
                        row.value, f"{row.field.currentText()} · {t('Invalid value')} · {hint}"
                    )
            groups.append(
                smart.group(*rules, mode=part.mode.currentData(), negate=part.negate.isChecked())
            )
        spec = smart.view(
            *groups,
            mode=self.mode.currentData(),
            media=self.media.currentData(),
            sort=self.sort.currentData(),
            descending=self.desc.isChecked() and self.desc.isEnabled(),
        )
        self.result_view = (name, spec)
        super().accept()


class SmartPicker(QWidget):
    """The saved query is persistent. The active view and column override are temporary."""

    def __init__(self, bar):
        super().__init__()
        self.bar = bar
        self.player = w = bar.player
        self.key = None
        self.order = None
        self.options = None
        self.setMaximumWidth(310)
        layout = horizontal(self)
        layout.setSpacing(3)
        self.combo = QComboBox()
        self.combo.setObjectName("smartViews")
        self.combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.combo.setMinimumWidth(128)
        self.combo.setMaximumWidth(228)
        self.combo.setMaxVisibleItems(12)
        self.combo.activated.connect(self.select)
        layout.addWidget(self.combo, 1)
        self.actions = w.button("list-filter", "Smart Views", self.menu)
        layout.addWidget(self.actions)
        self.play = w.button("play", "Play results", w.play_results)
        layout.addWidget(self.play)
        self.timer = QTimer(self)
        self.timer.setInterval(60000)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        if self.key and self.player.view == "Library" and not self.player.shutting_down:
            self.player.refresh_background()

    def definition(self):
        if not self.key:
            return None
        kind, name = self.key
        return (smart.PRESETS if kind == "preset" else self.player.s["smart_views"])[name]

    def update_choices(self):
        w = self.player
        options = (w.s["lang"], tuple(w.s["smart_views"]))
        combo = self.combo
        with QSignalBlocker(combo):
            if options != self.options:
                self.options = options
                combo.clear()
                combo.addItem(w.t("Smart Views"))
                self.keys = [None]
                for title in smart.PRESETS:
                    combo.addItem(w.t(title))
                    self.keys.append(("preset", title))
                if w.s["smart_views"]:
                    combo.insertSeparator(combo.count())
                    self.keys.append(None)
                    for name in w.s["smart_views"]:
                        combo.addItem(name)
                        self.keys.append(("saved", name))
                combo.setAccessibleName(w.t("Smart Views"))
            combo.setCurrentIndex(self.keys.index(self.key))
        combo.setToolTip(combo.currentText())
        self.play.setVisible(bool(self.key))

    def select(self, index):
        self.use(self.keys[index])

    def use(self, key):
        self.key = key
        self.order = None
        spec = self.definition()
        self.bar.values = dict.fromkeys(self.bar.values)
        if spec and spec["media"]:
            self.bar.values["kind"] = spec["media"]
        self.bar.revision = None
        self.player.sorted_by = None
        if spec and any(
            row["op"] in ("within", "older") for part in spec["groups"] for row in part["rules"]
        ):
            self.timer.start()
        else:
            self.timer.stop()
        self.player.refresh()

    def menu_entries(self):
        entries = [("New Smart View", self.edit)]
        if self.player.view == "Library" and self.player.visible:
            entries.append(self.player.request_menu)
        if self.key:
            entries.append(("Save a copy", lambda: self.edit(copy=True)))
        if self.key and self.key[0] == "saved":
            entries.append(("Edit Smart View", lambda: self.edit(existing=True)))
            names = list(self.player.s["smart_views"])
            if self.key[1] != names[0]:
                entries.append(("Move up", lambda: self.move(-1)))
            if self.key[1] != names[-1]:
                entries.append(("Move down", lambda: self.move(1)))
            entries.extend([None, ("Delete Smart View", self.delete)])
        return entries

    def menu(self):
        self.player.menu(self.menu_entries(), self.actions)

    def submenu(self, menu):
        self.player.fill(menu.addMenu(self.player.t("Smart Views")), self.menu_entries())

    def edit(self, *, existing=False, copy=False):
        w = self.player
        name = self.key[1] if existing else ""
        spec = (
            self.definition()
            if existing or copy
            else smart.view(smart.group(smart.rule()), media=self.bar.values["kind"] or "")
        )
        editor = SmartEditor(w, name, spec)
        if editor.exec():
            new, definition = editor.result_view
            views = w.s["smart_views"]
            if existing:
                w.s["smart_views"] = {
                    new if title == name else title: definition if title == name else value
                    for title, value in views.items()
                }
                queries = w.s["view_searches"]
                if "saved:" + name in queries:
                    queries["saved:" + new] = queries.pop("saved:" + name)
            else:
                views[new] = definition
            w.dirty()
            self.use(("saved", new))
        editor.deleteLater()

    def move(self, offset):
        w = self.player
        entries = list(w.s["smart_views"].items())
        index = list(w.s["smart_views"]).index(self.key[1])
        if 0 <= index + offset < len(entries):
            entries.insert(index + offset, entries.pop(index))
            w.s["smart_views"] = dict(entries)
            self.update_choices()
            w.dirty()

    def delete(self):
        w = self.player
        name = self.key[1]
        box = QMessageBox(QMessageBox.Icon.Question, w.t("Delete Smart View"), "", parent=w)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(w.t("Delete Smart View") + " · " + name + "?")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        if box.exec() == QMessageBox.StandardButton.Yes:
            del w.s["smart_views"][name]
            w.s["view_searches"].pop("saved:" + name, None)
            w.dirty()
            self.use(None)
        box.deleteLater()
