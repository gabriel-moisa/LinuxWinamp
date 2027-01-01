import appearance_tools
import modern_avs
import modern_milk
from test_linxamp import WindowCase
from test_modern_avs import BANDS, HEADER, WAVE, record


class Appearance(WindowCase):
    def test_theme_import_does_not_replace_custom_colors(self):
        w = self.w
        original = ["#002244"] * 4
        w.s["custom_themes"] = {"Test": original}
        data = appearance_tools.theme_data(w)
        data["colors"] = {"Test": ["#113355"] * 4}
        data["palette"] = "Test"
        appearance_tools.apply_theme(w, data)
        self.assertEqual(w.s["custom_themes"]["Test"], original)
        self.assertEqual(w.s["color_theme"], "Test (1)")
        with self.assertRaises(ValueError):
            appearance_tools.apply_theme(w, {"linxamp": 1, "layout": {}, "colors": {"A": ["#fff"]}})

    def test_visuals(self):
        self.assertIn("Copper Tide", modern_milk.PRESETS)
        preset = modern_avs._parse(HEADER + b"\x00" + record(16, 1))
        self.assertFalse(modern_avs.Renderer(preset).render((WAVE, WAVE), BANDS, 0.04).isNull())
