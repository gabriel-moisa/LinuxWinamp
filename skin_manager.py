"""Browse Classic archives and manage only copies made by this profile."""

import os
import re
import stat
import tempfile
import zipfile
import zlib
from pathlib import Path
from typing import ClassVar
from xml.etree import ElementTree

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QRegion
from PyQt6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
)

from classic_panels import Main
from dialogs import PlayerDialog
from playlists import publish_copy
from skin import (
    MODERN,
    MODERN_HEIGHT,
    MODERN_NAME,
    MODERN_WIDTH,
    SKIN_EXTENSIONS,
    SKIN_FILTER,
    Skin,
    directory,
    installed_groups,
)
from widgets import Elided, box, label


def show_manager(w):
    dialog = getattr(w, "skin_manager", None)
    if dialog is None:
        dialog = w.skin_manager = SkinManager(w)
        dialog.finished.connect(lambda: setattr(w, "skin_manager", None))
        dialog.open()
        dialog.fit_fields()
    else:
        dialog.raise_()
        dialog.activateWindow()
    return dialog


def details(path):
    """Read bounded, optional metadata only. Never load a supplied HTML page or screenshot."""
    files = {}
    try:
        with zipfile.ZipFile(path) as archive:
            for entry in archive.infolist():
                key = entry.filename.replace("\\", "/").rsplit("/", 1)[-1].lower()
                if (
                    key not in ("skininfo.xml", "readme.txt", "skin.txt", "info.txt")
                    or key in files
                    or entry.file_size > 65536
                    or entry.compress_type not in (0, 8)
                ):
                    continue
                raw = archive.read(entry)
                encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                try:
                    files[key] = raw.decode(encoding)
                except UnicodeError:
                    files[key] = raw.decode("cp1252", errors="replace")
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error):
        pass
    fields = {}
    xml = files.pop("skininfo.xml", "")
    if xml and "\x00" not in xml and not re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        try:
            for node in ElementTree.fromstring(xml).iter():
                key = node.tag.rsplit("}", 1)[-1].lower()
                if key in ("author", "description") and key not in fields:
                    value = "".join(node.itertext()).strip()
                    if value:
                        fields[key] = value
        except (ElementTree.ParseError, ValueError):
            pass
    for text in files.values():
        for key, value in re.findall(
            r"(?im)^[ \t]*(author|description|skin by|created by|designed by)\b[ \t:=\-]+(.+)$",
            text,
        ):
            fields.setdefault(
                "description" if key.lower() == "description" else "author", value.strip()
            )
    return fields.get("author", "")[:256], fields.get("description", "")[:2048]


def identity(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return None
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def managed(settings, path):
    record = settings["skin_copies"].get(str(path))
    if (
        not record
        or path.parent != directory(settings)
        or path.suffix.lower() not in SKIN_EXTENSIONS
    ):
        return False
    try:
        return record[:5] == identity(path)
    except OSError:
        return False


def copy_skin(settings, source, name=None):
    """Validate the exact staged bytes, then publish under an unused name."""
    folder = directory(settings)
    ext = source.suffix.lower()
    if ext not in SKIN_EXTENSIONS or not source.is_file() or source.stat().st_size > 8_000_000:
        raise ValueError("Invalid skin")
    stem = source.stem if name is None else name.strip()
    if stem.lower().endswith(ext):
        stem = stem[:-4].strip()
    if not stem or stem.startswith(".") or re.search(r"[/\\\x00-\x1f\x7f]", stem):
        raise ValueError("Invalid name")
    if len(stem.encode()) > 240:
        raise ValueError("Invalid name")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder, prefix=".skin-") as work:
        staged = Path(work) / ("copy" + ext)
        with source.open("rb") as stream, staged.open("xb") as output:
            os.fchmod(output.fileno(), 0o600)
            data = stream.read(8_000_001)
            if len(data) > 8_000_000:
                raise ValueError("Invalid skin")
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        try:
            Skin(staged)
        except ValueError as error:
            if ext == ".wal":
                raise
            raise ValueError("Invalid skin") from error
        staged_file = staged.stat()
        for number in range(1, 10000):
            suffix = f" ({number})" if number > 1 else ""
            target = folder / f"{stem}{suffix}{ext}"
            try:
                publish_copy(staged, target)
            except FileExistsError:
                if name is not None:
                    raise
                continue
            signature = identity(target)
            if not signature or signature[:2] != [staged_file.st_dev, staged_file.st_ino]:
                raise ValueError("File changed")
            settings["skin_copies"][str(target)] = [*signature, target.name]
            return target
    raise FileExistsError(stem)


class Preview(QLabel):
    """Render the real main panel offscreen without replacing the active desk."""

    names: ClassVar = {"main": "Play", "eq": "Equalizer", "playlist": "Queue"}
    grip = ()
    offset = 0

    def __init__(self, player, scale):
        super().__init__()
        self.w = player
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(round(275 * scale), round(116 * scale))
        self.panel = Main(self, "main")
        self.panel.hide()
        self.panel.logical_width, self.panel.logical_height = 275, 116
        self.panel.scale = scale
        self.panel.resize(self.size())

    # Main registers callbacks while drawing. The preview has no input surface.
    def ignore(self, *_):
        pass

    menu = toggle = shade = scale_toggle = ignore

    def display(self, skin):
        self.skin = skin
        self.title = MODERN_NAME if skin.path == MODERN else Path(skin.path).stem
        self.spectrum_colors = skin.palette
        self.ui = self.w.c
        self.panel.s = dict(self.w.s, skin_shaded=[], skin_dim_titles=False, modern_visual=False)
        width, height = (MODERN_WIDTH, MODERN_HEIGHT) if skin.artwork == MODERN else (275, 116)
        self.panel.logical_width, self.panel.logical_height = width, height
        scale = self.panel.scale = min(self.width() / width, self.height() / height)
        self.panel.resize(round(width * scale), round(height * scale))
        self.panel.backdrop = None
        image = self.panel.grab()
        # QWidget.grab includes the pixels outside a widget's shape mask.
        if shape := self.panel.frame_region():
            with QPainter(image) as painter:
                painter.setClipRegion(QRegion(self.panel.rect()) - shape)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                painter.fillRect(self.panel.rect(), Qt.GlobalColor.transparent)
        self.setPixmap(image)


class SkinManager(PlayerDialog):
    def __init__(self, player):
        super().__init__(player)
        self.player = player
        self.s = player.s
        self.t = t = player.t
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(t("Manage skins"))
        compact = self.work_area().width() < 680
        outer = box(self, True, 10, 14)
        outer.addWidget(label(self.windowTitle(), "brand"))
        body = box(self.scrollable_fields(), True, 8)
        self.folder = Elided("minor")
        self.folder.setAccessibleName(t("Skin folder"))
        body.addWidget(self.folder)
        tools = QGridLayout()
        for i, (name, action) in enumerate(
            (
                ("Change folder", self.choose),
                ("Default folder", lambda: self.change_folder("")),
                ("Rescan now", self.rescan),
                ("Import copy", self.import_copy),
            )
        ):
            tools.addWidget(self.button(name, action), *divmod(i, 2 if compact else 4))
        body.addLayout(tools)
        content = box(vertical=compact, gap=12)
        body.addLayout(content)
        self.list = QListWidget()
        self.list.setAccessibleName(t("Skins"))
        self.list.setUniformItemSizes(True)
        self.list.setMinimumSize(180, 110 if compact else 220)
        if compact:
            self.list.setFixedHeight(110)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list.currentRowChanged.connect(self.selected)
        self.list.itemActivated.connect(lambda: self.use_skin())
        content.addWidget(self.list, 1)
        side = box(vertical=True)
        self.preview = Preview(player, 1 if compact else 1.25)
        side.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignCenter)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        # Classic styles set the foreground globally. The editor's default
        # white viewport would hide light text on a dark skin.
        self.info.setStyleSheet("QPlainTextEdit { background: transparent; border: none; }")
        self.info.setAccessibleName(t("Description"))
        self.info.setFixedHeight(86)
        side.addWidget(self.info)
        content.addLayout(side)
        self.status = label()
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        changes = box()
        self.rename = self.button("Rename", self.rename_copy)
        self.remove = self.button("Remove", self.remove_copy)
        changes.addWidget(self.rename)
        changes.addWidget(self.remove)
        changes.addStretch()
        body.addLayout(changes)
        actions = box()
        actions.addStretch()
        actions.addWidget(self.button("Close", self.reject))
        self.use = self.button("Use skin", self.use_skin)
        self.use.setObjectName("primary")
        actions.addWidget(self.use)
        outer.addLayout(actions)
        self.paths = []
        self.rescan()
        self.fit_fields()

    def button(self, text, action):
        button = QPushButton(self.t(text))
        button.setAutoDefault(False)
        button.setObjectName("formAction")
        button.clicked.connect(lambda: action())
        return button

    def current(self):
        index = self.list.currentRow()
        if index == len(self.paths):
            return Path(MODERN)
        return self.paths[index] if 0 <= index < len(self.paths) else None

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, self.t("Skin folder"), str(directory(self.s)))
        if path:
            self.change_folder(path)

    def change_folder(self, path):
        try:
            chosen = str(Path(path).resolve(strict=True)) if path else ""
        except (OSError, RuntimeError, ValueError):
            chosen = ""
        if path and (
            not chosen or not os.path.isdir(chosen) or not os.access(chosen, os.R_OK | os.X_OK)
        ):
            self.status.setText(self.t("Folder unavailable"))
            return
        self.s["skin_folder"] = chosen
        self.player.dirty()
        self.rescan()

    def rescan(self, preferred=None):
        folder = directory(self.s)
        title = str(folder)
        if self.s["skin_folder"] and self.s["skin_folder"] != title:
            title = self.t("Folder unavailable") + " · " + title
        self.folder.show_text(title)
        preferred = preferred or self.current()
        first, rest = installed_groups(self.s)
        self.paths = first + rest
        active = Path(self.s["skin"]) if self.s["skin"] else None
        selected = preferred if preferred in self.paths else active
        if active and str(active) != MODERN and active not in self.paths and active.is_file():
            if self.paths and preferred != active:
                selected = self.paths[0]
            self.paths.append(active)
        self.list.blockSignals(True)
        self.list.clear()
        for i, path in enumerate(self.paths):
            self.list.addItem(("★ " if i < len(first) else "") + path.stem)
            self.list.item(i).setToolTip(str(path))
        self.list.addItem(MODERN_NAME + " · LinxAmp")
        default = len(self.paths) if str(selected) == MODERN else 0
        self.list.setCurrentRow(self.paths.index(selected) if selected in self.paths else default)
        self.list.blockSignals(False)
        self.selected()

    def selected(self):
        path = self.current()
        owned = bool(path and managed(self.s, path))
        self.rename.setEnabled(owned)
        self.remove.setEnabled(owned)
        self.use.setEnabled(False)
        self.preview.clear()
        self.info.clear()
        if path is None:
            self.status.setText(self.t("No results"))
            return
        if str(path) == MODERN:
            self.status.setText("LinxAmp")
            self.preview.display(Skin(MODERN))
            self.info.setPlainText(
                MODERN_NAME + "\n" + self.t("Author") + " · Winamp Modern++ (WACUP) / LinxAmp"
            )
            self.use.setEnabled(True)
            return
        self.status.setText(self.t("Managed copy" if owned else "External file"))
        try:
            skin = Skin(path)
        except ValueError as error:
            self.preview.setText(self.t("Invalid skin"))
            if path.suffix.lower() == ".wal":
                self.info.setPlainText(self.t(str(error)))
            return
        self.preview.display(skin)
        if skin.wal:
            author, description = skin.wal.author, skin.wal.description
            self.status.setText(self.status.text() + " · " + self.t("Static Modern skin"))
        else:
            author, description = details(path)
        byline = self.t("Author") + " · " + author if author else ""
        self.info.setPlainText("\n".join(filter(None, (byline, description))) or path.name)
        self.use.setEnabled(True)

    def use_skin(self):
        path = self.current()
        if path and self.use.isEnabled():
            self.player.set_skin(str(path))
            if self.s["skin"] == str(path):
                self.accept()

    def import_copy(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.t("Import copy"), str(directory(self.s)), SKIN_FILTER
        )
        if path:
            self.save_copy(Path(path))

    def save_copy(self, source, name=None):
        try:
            if name is not None and not managed(self.s, source):
                raise ValueError("File changed")
            target = copy_skin(self.s, source, name)
            self.player.dirty()
            if name is not None:
                copies = self.s["skin_copies"]
                copies[str(target)][-1] = copies[str(source)][-1]
                self.drop(source, str(target))
            self.rescan(target)
        except FileExistsError:
            self.status.setText(self.t("Name already in use"))
        except (OSError, ValueError) as error:
            self.status.setText(self.t(str(error)))

    def rename_copy(self):
        path = self.current()
        if path and managed(self.s, path):
            name, ok = QInputDialog.getText(self, self.t("Rename"), self.t("Name"), text=path.stem)
            if ok and name != path.stem:
                self.save_copy(path, name)

    def drop(self, path, replacement):
        if not managed(self.s, path):
            raise ValueError("File changed")
        active = self.s["skin"]
        if active and (
            active == str(path) or (Path(active).exists() and Path(active).samefile(path))
        ):
            self.player.set_skin(replacement)
            if self.s["skin"] != replacement:
                raise ValueError("File changed")
        if not managed(self.s, path):
            raise ValueError("File changed")
        path.unlink()
        del self.s["skin_copies"][str(path)]
        self.player.dirty()

    def remove_copy(self):
        path = self.current()
        if not path or not managed(self.s, path):
            return
        if (
            QMessageBox.question(
                self,
                self.t("Remove"),
                self.t("Remove this managed copy?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            try:
                self.drop(path, "")
                self.rescan()
            except (OSError, ValueError) as error:
                self.status.setText(self.t(str(error)))
