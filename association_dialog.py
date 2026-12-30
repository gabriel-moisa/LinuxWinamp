"""One-time invitation and Settings dialog for per-user file associations."""

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QDialogButtonBox, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem

import file_associations as files
import launcher
from dialogs import PlayerDialog
from widgets import box, label

CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked


class TypeTree(QTreeWidget):
    """Make the file-type cell a checkbox target while keeping the tree arrows separate."""

    pressed_type = None

    def type_at(self, event):
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        if not index.isValid() or index.column() != 0:
            return None
        item = self.itemFromIndex(index)
        rect = self.visualRect(index)
        if not item.childCount():
            rect.adjust(-5, 0, 5, 0)
        return item if rect.contains(pos) else None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.pressed_type = self.type_at(event)
            if self.pressed_type is not None:
                self.setCurrentItem(self.pressed_type, 0)
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.pressed_type is not None:
            item, self.pressed_type = self.pressed_type, None
            if item is self.type_at(event):
                item.setCheckState(0, UNCHECKED if item.checkState(0) == CHECKED else CHECKED)
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.type_at(event) is not None:
            # The first click already toggled the row.
            return
        super().mouseDoubleClickEvent(event)


class AssociationDialog(PlayerDialog):
    def __init__(self, window, parent, *, first):
        super().__init__(parent)
        self.setObjectName("fileAssociations")
        self.setWindowTitle(window.t("File associations"))
        self.t = window.t
        self.rows = []
        layout = box(self, True, 10, 18)
        title = box()
        badge = label()
        badge.setPixmap(window.windowIcon().pixmap(32, 32))
        title.addWidget(badge)
        title.addWidget(label(self.windowTitle(), "brand"), 1)
        layout.addLayout(title)
        for text, style in (
            ("Choose which files open in LinuxWinamp when you double-click them.", ""),
            (
                "Only checked types will change. You can return here from Settings (Ctrl+P).",
                "minor",
            ),
        ):
            line = label(self.t(text), style)
            line.setWordWrap(True)
            layout.addWidget(line)

        tools = box()
        for caption, action in (
            ("Common audio", self.select_common_audio),
            ("Select all", lambda: self.select_types(CHECKED)),
            ("Select none", lambda: self.select_types(UNCHECKED)),
        ):
            button = QPushButton(self.t(caption))
            button.setObjectName("formAction")
            button.setAutoDefault(False)
            button.clicked.connect(action)
            tools.addWidget(button)
        tools.addStretch()
        self.count = label("", "accent")
        tools.addWidget(self.count)
        layout.addLayout(tools)
        tree = self.tree = TypeTree()
        tree.setObjectName("associationTypes")
        tree.setAccessibleName(self.windowTitle())
        tree.setHeaderLabels([self.t("File type"), self.t("Current app")])
        tree.setUniformRowHeights(True)
        tree.setIndentation(18)
        tree.setAllColumnsShowFocus(True)
        tree.setColumnWidth(0, 282)
        tree.header().setSectionsMovable(False)
        tree.setMinimumHeight(90)
        layout.addWidget(tree, 1)
        for group, formats in files.GROUPS.items():
            section = QTreeWidgetItem(tree, [self.t(group)])
            section.setFlags(section.flags() | Qt.ItemFlag.ItemIsAutoTristate)
            font = section.font(0)
            font.setBold(True)
            section.setFont(0, font)
            for name, types in formats:
                row = QTreeWidgetItem(section, [name])
                row.setCheckState(0, UNCHECKED)
                row.setToolTip(0, "\n".join(types))
                self.rows.append((row, types))
            section.setExpanded(True)
        if first:
            self.select_common_audio()
        self.refresh_apps()

        buttons = QDialogButtonBox(self)
        skip = buttons.addButton(
            self.t("Skip" if first else "Cancel"), buttons.ButtonRole.RejectRole
        )
        self.apply = buttons.addButton(self.t("Set as default"), buttons.ButtonRole.AcceptRole)
        self.apply.setObjectName("primary")
        self.apply.setAutoDefault(False)
        skip.setDefault(True)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.commit)
        layout.addWidget(buttons)
        tree.itemChanged.connect(self.update_count)
        self.update_count()
        self.resize(QSize(565, 578).boundedTo(self.work_area().size() - QSize(24, 76)))

    def refresh_apps(self):
        for row, types in self.rows:
            names = []
            for mime in types:
                app = files.current_app(mime)
                name = app.get_display_name() if app else self.t("No default")
                if name not in names:
                    names.append(name)
            caption = " / ".join(names)
            row.setText(1, caption)
            row.setToolTip(1, caption)

    def select_types(self, state):
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(0, state)

    def select_common_audio(self):
        # Replace the entire selection, including any previously checked videos.
        for row, types in self.rows:
            row.setCheckState(0, CHECKED if files.COMMON_AUDIO.issuperset(types) else UNCHECKED)

    def update_count(self):
        count = sum(row.checkState(0) == CHECKED for row, _ in self.rows)
        self.apply.setEnabled(bool(count))
        self.count.setText(f"{count} / {len(self.rows)}")

    def commit(self):
        selected = [(row, types) for row, types in self.rows if row.checkState(0) == CHECKED]
        if not selected:
            return
        failed = files.apply_defaults(mime for _, types in selected for mime in types)
        if not failed:
            self.accept()
            return
        # The desktop can accept some types and refuse others. Keep the
        # failed rows visible for review without claiming a complete save.
        names = []
        for row, types in selected:
            if any(mime in failed for mime in types):
                names.append(row.text(0))
            else:
                row.setCheckState(0, UNCHECKED)
        self.refresh_apps()
        QMessageBox.warning(
            self,
            self.windowTitle(),
            self.t("Could not change the default app for these file types.")
            + "\n\n"
            + ", ".join(names),
        )


def show_associations(window, settings=None):
    if launcher.PREVIEW:
        return
    first = settings is None
    if first and window.s["association_prompt_seen"]:
        return
    if not files.installed_app():
        if not first:
            QMessageBox.information(
                settings,
                window.t("File associations"),
                window.t("Install the LinuxWinamp desktop launcher first."),
            )
        return
    dialog = AssociationDialog(window, settings or window, first=first)
    dialog.finished.connect(dialog.deleteLater)
    dialog.open()
    # Persist only that we offered the choice. Never reapply previous choices
    # after another application or the user changes a desktop default.
    if not window.s["association_prompt_seen"]:
        window.s["association_prompt_seen"] = True
        window.dirty()
    return dialog
