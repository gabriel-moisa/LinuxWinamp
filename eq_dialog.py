"""Live equalizer controls and user preset management."""

from functools import partial
from pathlib import Path

from PyQt6.QtCore import QSignalBlocker, Qt
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QInputDialog,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from dialogs import PlayerDialog
from equalizer import (
    PRESET_GROUPS,
    PRESETS,
    export_preset,
    frequencies,
    import_presets,
    read_presets,
)
from playlists import music_location
from widgets import Slider, box, label


def preset_menu(parent, player, select, current):
    """Offer the same short menus in the editor and the Classic EQ panel."""
    menu = QMenu(parent)

    def add(target, name):
        action = target.addAction(name.replace("&", "&&"))
        action.setData(name)
        action.setCheckable(True)
        action.setChecked(name == current)
        action.triggered.connect(lambda checked=False: select(name))

    def group(title, presets):
        submenu = menu.addMenu(player.t(title))
        if current in presets:
            font = submenu.menuAction().font()
            font.setBold(True)
            submenu.menuAction().setFont(font)
        for name in presets:
            add(submenu, name)

    add(menu, "Flat")
    if player.s["presets"]:
        group("My presets", player.s["presets"])
    menu.addSeparator()
    for title, presets in PRESET_GROUPS.items():
        group(title, presets)
    return menu


class GainSlider(Slider):
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(False)
            self.setValue(0)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class EqualizerDialog(PlayerDialog):
    def __init__(self, window):
        super().__init__(window)
        self.player = window
        self.t = window.t
        self.settings = window.s
        self.setMinimumWidth(665)
        body = box(self, True, 16, 20)
        top = box()
        self.heading = label("", "brand")
        top.addWidget(self.heading)
        top.addStretch()
        self.enabled = QCheckBox()
        self.enabled.setChecked(self.settings["enabled"])
        self.enabled.toggled.connect(partial(window.option, "enabled"))
        top.addWidget(self.enabled)
        self.auto = QCheckBox()
        self.auto.setChecked(self.settings["eq_auto"])
        self.auto.toggled.connect(partial(window.option, "eq_auto"))
        top.addWidget(self.auto)
        body.addLayout(top)

        bar = box(gap=6)
        self.preset = QComboBox()
        self.preset.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.preset.setMinimumContentsLength(12)
        self.preset.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.preset.activated.connect(self.select_preset)
        self.preset.setMaxVisibleItems(12)
        bar.addWidget(self.preset, 1)
        self.browse = window.button("list-filter", "Browse presets", self.browse_presets)
        bar.addWidget(self.browse)
        self.layout_choice = QComboBox()
        for key in ("Classic", "ISO"):
            self.layout_choice.addItem(key, key)
        self.layout_choice.setCurrentIndex(self.layout_choice.findData(self.settings["eq_layout"]))
        self.layout_choice.activated.connect(self.choose_layout)
        bar.addWidget(self.layout_choice)
        bar.addWidget(window.button("save", "Save preset", self.save_preset))
        bar.addWidget(window.button("rotate-ccw", "Reset", lambda: self.apply("Flat")))
        self.menu_button = window.button("ellipsis", "Menu", self.menu)
        bar.addWidget(self.menu_button)
        body.addLayout(bar)

        self.sliders = []
        self.values = []
        self.labels = []
        bank_widget = QWidget()
        bank_widget.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        bank = box(bank_widget, gap=6)
        for i, gain in enumerate(self.settings["eq"]):
            if i == 1:
                bank.addSpacing(8)
            column = box(vertical=True, gap=7)
            editor = QDoubleSpinBox()
            editor.setObjectName("gain")
            editor.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            editor.setRange(-12, 12)
            editor.setDecimals(1)
            editor.setSingleStep(0.1)
            editor.setValue(gain)
            editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
            editor.setKeyboardTracking(False)
            editor.setFixedWidth(48)
            self.values.append(editor)
            column.addWidget(editor, 0, Qt.AlignmentFlag.AlignCenter)
            slider = GainSlider(-120, 120, round(10 * gain), True)
            slider.setPageStep(10)
            slider.setFixedHeight(154)
            self.sliders.append(slider)
            column.addWidget(slider, 0, Qt.AlignmentFlag.AlignCenter)
            caption = label()
            self.labels.append(caption)
            column.addWidget(caption, 0, Qt.AlignmentFlag.AlignCenter)
            bank.addLayout(column, 1)
            slider.valueChanged.connect(partial(self.gain_changed, i))
            editor.valueChanged.connect(lambda value, s=slider: s.setValue(round(10 * value)))
        body.addWidget(bank_widget)
        self.refresh_presets()

        pan_widget = QWidget()
        pan_widget.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        pan = box(pan_widget)
        self.balance_label = label()
        pan.addWidget(self.balance_label)
        pan.addWidget(label("L"))
        self.balance = Slider(-100, 100, self.settings["balance"])
        self.balance.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.balance.valueChanged.connect(self.balance_changed)
        pan.addWidget(self.balance, 1)
        pan.addWidget(label("R"))
        self.balance_value = label(str(self.settings["balance"]), "accent")
        self.balance_value.setMinimumWidth(35)
        self.balance_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pan.addWidget(self.balance_value)
        pan.addWidget(window.button("rotate-ccw", "Reset", lambda: self.balance.setValue(0)))
        body.addWidget(pan_widget)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.translate_controls()

    def translate_controls(self):
        self.setWindowTitle(self.t("Equalizer"))
        self.heading.setText(self.windowTitle())
        self.enabled.setText(self.t("Enabled"))
        self.auto.setText(self.t("Auto EQ"))
        self.preset.setAccessibleName(self.t("Preset"))
        self.preset.setItemText(self.preset.count() - 1, self.t("Custom"))
        self.preset.setToolTip(self.preset.currentText())
        self.layout_choice.setAccessibleName(self.t("Frequency bands"))
        for i in range(self.layout_choice.count()):
            self.layout_choice.setItemText(i, self.t(self.layout_choice.itemData(i)))
        self.balance_label.setText(self.t("Balance"))
        self.balance.setAccessibleName(self.t("Balance"))
        self.update_captions()

    def sync_controls(self):
        for control, key in (
            (self.enabled, "enabled"),
            (self.auto, "eq_auto"),
            (self.balance, "balance"),
        ):
            with QSignalBlocker(control):
                if key != "balance":
                    control.setChecked(self.settings[key])
                else:
                    control.setValue(self.settings[key])
                    self.balance_value.setText(str(self.settings[key]))
        for i, gain in enumerate(self.settings["eq"]):
            if self.sliders[i].value() != round(10 * gain):
                with QSignalBlocker(self.sliders[i]), QSignalBlocker(self.values[i]):
                    self.sliders[i].setValue(round(10 * gain))
                    self.values[i].setValue(gain)
                self.update_gain_text(i)
        # Two names can share a curve, and distinct gains can round to the same slider value.
        if self.last_choice != self.settings["eq_choice"] or self.last_eq != self.settings["eq"]:
            self.identify()

    def choose_layout(self, index):
        self.player.option("eq_layout", self.layout_choice.itemData(index))
        self.update_captions()

    def update_captions(self):
        for i, hz in enumerate((0, *frequencies(self.settings["eq_layout"]))):
            name = self.t("Preamp") if not hz else f"{hz:g} Hz"
            text = "Pre" if not hz else f"{hz:g}" if hz < 1000 else f"{hz / 1000:g}k"
            self.labels[i].setText(text)
            self.labels[i].setToolTip(name)
            self.sliders[i].setAccessibleName(name)
            self.values[i].setAccessibleName(name + " · dB")
            self.update_gain_text(i)

    def update_gain_text(self, i):
        text = f"{self.sliders[i].value() / 10:+.1f} dB"
        self.sliders[i].setToolTip(text)
        self.sliders[i].setAccessibleDescription(text)
        self.values[i].setToolTip(text)

    def gain_changed(self, i, value):
        with QSignalBlocker(self.values[i]):
            self.values[i].setValue(value / 10)
        self.update_gain_text(i)
        self.player.option("eq", [s.value() / 10 for s in self.sliders])
        self.identify()

    def balance_changed(self, value):
        self.balance_value.setText(str(value))
        self.player.option("balance", value)

    def refresh_presets(self):
        self.preset.clear()
        for name in sorted(PRESETS, key=lambda n: (n != "Flat", n.casefold())):
            self.preset.addItem(name, name)
        for name in self.settings["presets"]:
            self.preset.addItem(name, name)
        self.preset.addItem(self.t("Custom"), None)
        self.identify()

    def presets_changed(self, preferred):
        self.settings["eq_choice"] = preferred or ""
        self.refresh_presets()
        self.player.dirty()
        if picker := getattr(self.player, "preset_window", None):
            picker.refresh_presets()
        if self.player.desk:
            self.player.desk.sync()

    def identify(self):
        self.last_choice = self.settings["eq_choice"]
        self.last_eq = self.settings["eq"].copy()
        name = self.player.eq_preset_name()
        index = self.preset.findData(name) if name else self.preset.count() - 1
        self.preset.setCurrentIndex(index)
        self.preset.setToolTip(self.preset.currentText())

    def select_preset(self, index):
        name = self.preset.itemData(index)
        if name is None:
            self.identify()
        else:
            self.apply(name)

    def apply(self, name):
        self.player.apply_eq_preset(name)
        self.sync_controls()

    def browse_presets(self):
        menu = preset_menu(self, self.player, self.apply, self.preset.currentData())
        self.player.exec_menu(menu, self.browse)

    def menu(self):
        menu = QMenu(self)
        menu.addAction(self.t("Import presets"), self.load_presets)
        menu.addAction(self.t("Export preset"), self.export_current)
        menu.addSeparator()
        remove = menu.addAction(self.t("Delete preset"), self.delete_preset)
        remove.setEnabled(self.preset.currentData() in self.settings["presets"])
        menu.exec(self.menu_button.mapToGlobal(self.menu_button.rect().bottomLeft()))
        menu.deleteLater()

    def confirm(self, key):
        return (
            QMessageBox.question(
                self,
                self.t("Equalizer"),
                self.t(key),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        )

    def save_preset(self):
        name, ok = QInputDialog.getText(self, self.t("Save preset"), self.t("Name"))
        name = name.strip()
        if not ok or not name:
            return
        if name.casefold() in {n.casefold() for n in (*PRESETS, self.t("Custom"))}:
            self.player.error(self.t("Name already used"))
            return
        saved = self.settings["presets"]
        existing = next((n for n in saved if n.casefold() == name.casefold()), None)
        if existing:
            if not self.confirm("Replace existing preset?"):
                return
            name = existing
        saved[name] = self.settings["eq"].copy()
        self.presets_changed(name)

    def delete_preset(self):
        name = self.preset.currentData()
        if name in self.settings["presets"] and self.confirm("Delete preset"):
            del self.settings["presets"][name]
            self.presets_changed(None)

    def load_presets(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.t("Import presets"), music_location(), "Winamp (*.eqf *.EQF *.q1 *.Q1)"
        )
        if not paths:
            return
        try:
            entries = [item for path in paths for item in read_presets(path)]
        except (ValueError, OSError) as exc:
            self.player.error(self.t(str(exc)))
            return
        imported = import_presets(self.settings["presets"], entries, self.t("Custom"))
        self.presets_changed(self.preset.currentData())
        # Importing a library must not unexpectedly change the active sound.
        self.preset.showPopup()
        self.preset.view().scrollTo(self.preset.model().index(self.preset.findData(imported[0]), 0))

    def export_current(self):
        name = self.preset.currentText()
        filename = name.replace("/", "-").replace("\\", "-") + ".eqf"
        path, _ = QFileDialog.getSaveFileName(
            self, self.t("Export preset"), music_location(filename), "Winamp (*.eqf)"
        )
        if not path:
            return
        if not path.lower().endswith(".eqf"):
            path += ".eqf"
            if Path(path).exists() and not self.confirm("Replace existing file?"):
                return
        try:
            export_preset(path, name, self.settings["eq"])
        except (ValueError, OSError) as exc:
            self.player.error(self.t(str(exc)))
