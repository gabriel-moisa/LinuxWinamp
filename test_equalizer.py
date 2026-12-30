"""Shared equalizer presets, user libraries and both player interfaces."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from equalizer import (
    PRESET_GROUPS,
    PRESETS,
    current_preset,
    export_preset,
    frequencies,
    import_presets,
    read_presets,
    valid_gains,
)
from languages import LANGS
from modern_tools import choose_preset
from skin import MODERN
from state import validate
from test_linuxwinamp import WindowCase, wait_for


class TestPresetLibrary(unittest.TestCase):
    def test_curves_are_distinct_and_all_have_menu_entries(self):
        names = ["Flat", *(name for group in PRESET_GROUPS.values() for name in group)]
        self.assertEqual(len(names), 50)
        self.assertEqual(len({n.casefold() for n in names}), len(names))
        self.assertEqual(set(names), PRESETS.keys())
        self.assertEqual(len({tuple(g) for g in PRESETS.values()}), len(names))
        for name, gains in PRESETS.items():
            with self.subTest(preset=name):
                self.assertTrue(valid_gains(gains))
                self.assertTrue(all(g == round(g, 1) for g in gains))
                self.assertEqual(gains[0], 0.0)
        self.assertEqual(PRESETS["Flat"], [0] * 11)
        for locale, (_, text) in LANGS.items():
            with self.subTest(locale=locale):
                for key in ("Browse presets", "My presets", *PRESET_GROUPS):
                    self.assertTrue(text[key].strip())

    def test_preserve_user_curves_with_newly_reserved_names_and_existing_suffixes(self):
        raw = {
            "Deep House": [-1] * 11,
            "deep HOUSE (2)": [2] * 11,
            "cLuB": [-3] * 11,
            "R&B": [4] * 11,
            "My own": PRESETS["Rock"].copy(),
            "Invalid": [13] * 11,
        }
        for order in (raw, dict(reversed(list(raw.items())))):
            settings = validate({"presets": order, "eq": raw["Deep House"]})
            saved = settings["presets"]
            self.assertEqual(len(saved), 5)
            self.assertEqual(saved["Deep House (3)"], raw["Deep House"])
            self.assertEqual(saved["deep HOUSE (2)"], raw["deep HOUSE (2)"])
            self.assertEqual(saved["cLuB (2)"], raw["cLuB"])
            self.assertEqual(saved["R&B (2)"], raw["R&B"])
            self.assertEqual(current_preset(settings), "Deep House (3)")
            self.assertEqual(validate(settings)["presets"], saved)
            settings["eq"] = PRESETS["Rock"].copy()
            self.assertEqual(current_preset(settings, "My own"), "My own")
        self.assertIn("Deep House", raw)

    def test_each_preset_roundtrips_as_eqf_and_import_keeps_both_names(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "current.eqf"
            saved = {}
            for name, gains in PRESETS.items():
                with self.subTest(preset=name):
                    export_preset(path, name, gains)
                    entries = read_presets(path)
                    self.assertEqual(import_presets(saved, entries, "Custom"), [name + " (2)"])
                    for value, decoded in zip(gains, saved[name + " (2)"], strict=True):
                        self.assertAlmostEqual(value, decoded, delta=0.21)
            self.assertEqual(validate({"presets": saved})["presets"], saved)

    def test_choice_is_only_a_hint_for_an_existing_matching_curve(self):
        rock = PRESETS["Rock"].copy()
        raw = {"eq": rock, "presets": {"My rock": rock.copy()}}
        self.assertEqual(validate(raw)["eq_choice"], "")
        for choice in ("Rock", "My rock", "Missing", "Flat", [], None):
            with self.subTest(choice=choice):
                settings = validate(dict(raw, eq_choice=choice))
                expected = choice if choice in ("Rock", "My rock") else ""
                self.assertEqual(settings["eq_choice"], expected)
                self.assertEqual(settings["eq"], rock)
        raw.update(eq_choice="My rock", presets={})
        self.assertEqual(validate(raw)["eq_choice"], "")


class TestPresetControls(WindowCase):
    def menu_for(self, show):
        with patch.object(self.w, "exec_menu") as execute:
            show()
        execute.assert_called_once()
        menu = execute.call_args.args[0]
        return menu

    @staticmethod
    def actions(menu):
        for action in menu.actions():
            if action.menu():
                yield from TestPresetControls.actions(action.menu())
            elif action.data() is not None:
                yield action

    def test_all_presets_drive_both_layouts_on_a_paused_track(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.05)
        w.toggle()
        deck = w.engine.current
        w.set_volume(27)
        w.option("balance", 19)
        w.option("mute", True)
        w.option("eq_auto", True)
        w.eq_dialog()
        dlg = w.equalizer
        for layout in ("ISO", "Classic"):
            index = dlg.layout_choice.findData(layout)
            dlg.layout_choice.setCurrentIndex(index)
            dlg.layout_choice.activated.emit(index)
            self.assertEqual([band.props.freq for band in deck.bands], frequencies(layout))
            for name, gains in PRESETS.items():
                with self.subTest(layout=layout, preset=name):
                    dlg.values[0].setValue(-6.5)
                    w.option("enabled", False)
                    dlg.preset.activated.emit(dlg.preset.findData(name))
                    self.assertTrue(dlg.enabled.isChecked())
                    self.assertEqual(dlg.preset.currentData(), name)
                    self.assertEqual([slider.value() / 10 for slider in dlg.sliders], gains)
                    self.assertEqual([editor.value() for editor in dlg.values], gains)
                    self.assertEqual(dlg.values[0].value(), 0.0)
                    self.assertEqual(deck.pre.props.amplification, 1.0)
                    self.assertEqual([band.props.gain for band in deck.bands], gains[1:])
                    self.assertEqual(w.s["track_eq"][w.src], gains)
                    self.assertIsNot(w.s["eq"], gains)
                    self.assertIsNot(w.s["track_eq"][w.src], w.s["eq"])
                    self.assertEqual(deck.master.props.amplification, 0)
                    self.assertEqual(w.engine.state, "Paused")
        w.option("mute", False)
        self.assertAlmostEqual(deck.master.props.amplification, 0.27, 5)
        self.assertEqual(w.s["balance"], 19)

    def test_browsing_changes_nothing_until_selection_and_preserves_ampersands(self):
        w = self.w
        w.s["presets"]["A&B"] = [0.5] * 11
        w.option("enabled", False)
        w.eq_dialog()
        dlg = w.equalizer
        original = w.s["eq"].copy()
        menu = self.menu_for(dlg.browse.click)
        self.assertIs(menu.parent(), dlg)
        self.assertEqual(w.s["eq"], original)
        self.assertFalse(w.s["enabled"])
        actions = {a.data(): a for a in self.actions(menu)}
        self.assertEqual(set(actions), PRESETS.keys() | {"A&B"})
        for name in ("R&B", "Full Bass & Treble", "Drum & Bass", "A&B"):
            self.assertEqual(actions[name].text().replace("&&", "&"), name)
            actions[name].trigger()
            self.assertEqual(dlg.preset.currentData(), name)
            self.assertTrue(dlg.enabled.isChecked())
        self.assertEqual(w.s["eq"], [0.5] * 11)
        self.assertEqual(
            [a.data() for a in self.actions(self.menu_for(dlg.browse.click)) if a.isChecked()],
            ["A&B"],
        )
        dlg.sliders[1].setValue(29)
        self.assertIsNone(dlg.preset.currentData())
        self.assertEqual(w.s["presets"]["A&B"], [0.5] * 11)

    def test_classic_menu_follows_the_eq_when_detached_and_keeps_settings(self):
        w = self.w
        w.s.update(skin_panels=["eq", "playlist"], skin_scale=125)
        w.set_skin(self.classic_skin())
        eq = w.desk.panels["eq"]
        for detached in (False, True):
            if detached:
                w.desk.detach("eq")
            menu = self.menu_for(eq.presets)
            self.assertIs(menu.parent(), eq.window())
            self.assertEqual(menu.actions()[-1].text(), w.t("Settings"))
            items = {a.data(): a for a in self.actions(menu)}
            self.assertEqual(set(items), PRESETS.keys())
            name = "Deep House" if not detached else "Classic Rock"
            items[name].trigger()
            self.assertEqual(w.s["eq"], PRESETS[name])
            self.assertIn(name, eq.describe_control("Presets"))
            self.assertTrue(w.s["enabled"])
            if not detached:
                menu.actions()[-1].trigger()
            self.assertEqual(w.equalizer.preset.currentText(), name)
            checked = [a.data() for a in self.actions(self.menu_for(eq.presets)) if a.isChecked()]
            self.assertEqual(checked, [name])
        self.assertEqual(self.reopen().s["eq"], PRESETS["Classic Rock"])

    def test_selected_user_name_survives_opening_the_full_editor_with_identical_gains(self):
        w = self.w
        w.s["presets"]["My copy"] = PRESETS["Rock"].copy()
        w.s["skin_panels"] = ["eq"]
        w.set_skin(self.classic_skin())
        eq = w.desk.panels["eq"]
        actions = {a.data(): a for a in self.actions(self.menu_for(eq.presets))}
        actions["My copy"].trigger()
        self.assertIn("My copy", eq.describe_control("Presets"))
        w.eq_dialog()
        self.assertEqual(w.equalizer.preset.currentData(), "My copy")
        actions = {a.data(): a for a in self.actions(self.menu_for(eq.presets))}
        actions["Rock"].trigger()
        self.assertEqual(w.equalizer.preset.currentData(), "Rock")
        self.assertIn("Rock", eq.describe_control("Presets"))

    def test_modern_browse_updates_open_editor_and_reloads_the_chosen_copy(self):
        w = self.w
        w.s.update(skin_panels=["eq"], skin_scale=130)
        w.s["presets"]["My copy"] = PRESETS["Rock"].copy()
        w.set_skin(MODERN)
        w.eq_dialog()
        w.apply_eq_preset("Rock")
        for choice in ("My copy", "Rock", "My copy"):
            choose_preset(w)
            picker = w.preset_window
            item = picker.names.findItems(choice, Qt.MatchFlag.MatchExactly)[0]
            picker.names.setCurrentItem(item)
            picker.apply()
            self.assertEqual(w.equalizer.preset.currentData(), choice)
            self.assertEqual(w.equalizer.preset.toolTip(), choice)
            self.assertEqual(w.s["eq"], PRESETS["Rock"])
        w = self.reopen()
        self.assertEqual(w.eq_preset_name(), "My copy")
        w.eq_dialog()
        self.assertEqual(w.equalizer.preset.currentData(), "My copy")
        self.assertIn("My copy", w.desk.panels["eq"].describe_control("Presets"))
        with patch.object(w.equalizer, "confirm", return_value=True):
            w.equalizer.delete_preset()
        self.assertEqual(w.equalizer.preset.currentData(), "Rock")
        self.assertEqual(self.reopen().eq_preset_name(), "Rock")

    def test_bank_changes_refresh_the_drawer_without_reapplying_gains(self):
        w = self.w
        w.s["skin_panels"] = ["eq"]
        w.set_skin(MODERN)
        w.eq_dialog()
        dlg = w.equalizer
        panel = w.desk.panels["eq"]
        panel.hover_control("Presets")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "curve.eqf"
            export_preset(path, "Imported", [1.5] * 11)
            gains = read_presets(path)[0][1]
            w.option("eq", gains.copy())
            self.assertIsNone(dlg.preset.currentData())
            with (
                patch.object(w, "configure_decks") as configure,
                patch.object(w, "preset_window", create=True) as picker,
                patch.object(panel, "update", wraps=panel.update) as update,
                patch("eq_dialog.QInputDialog.getText", return_value=("My copy", True)),
                patch("eq_dialog.QFileDialog.getOpenFileNames", return_value=([str(path)], "")),
                patch.object(dlg.preset, "showPopup"),
                patch.object(dlg, "confirm", return_value=True),
            ):
                for action, expected in (
                    (dlg.save_preset, "My copy"),
                    (dlg.load_presets, "My copy"),
                    (dlg.delete_preset, "Imported"),
                    (dlg.delete_preset, None),
                    (dlg.load_presets, "Imported"),
                ):
                    update.reset_mock()
                    picker.refresh_presets.reset_mock()
                    action()
                    update.assert_called()
                    picker.refresh_presets.assert_called_once_with()
                    self.assertEqual(w.s["eq"], gains)
                    self.assertEqual(dlg.preset.currentData(), expected)
                    self.assertIn(expected or w.t("Custom"), panel.toolTip())
                configure.assert_not_called()
        self.assertEqual(self.reopen().eq_preset_name(), "Imported")

    def test_localized_menu_and_user_name_collisions(self):
        w = self.w
        w.s["lang"] = "ro"
        w.eq_dialog()
        dlg = w.equalizer
        self.assertEqual(dlg.browse.accessibleName(), w.t("Browse presets"))
        menu = self.menu_for(dlg.browse.click)
        groups = [a.text() for a in menu.actions() if a.menu()]
        self.assertEqual(groups, [w.t(g) for g in PRESET_GROUPS])
        with (
            patch("eq_dialog.QInputDialog.getText", return_value=(" deep HOUSE ", True)),
            patch.object(w, "error") as error,
        ):
            dlg.save_preset()
        error.assert_called_once_with(w.t("Name already used"))
        self.assertFalse(w.s["presets"])
        dlg.preset.setFocus()
        QTest.keyClicks(dlg.preset, "Techno")
        self.assertEqual(dlg.preset.currentData(), "Techno")
        dlg.delete_preset()
        self.assertEqual(dlg.preset.currentText(), "Techno")
        self.assertEqual(w.s["eq"], PRESETS["Techno"])
