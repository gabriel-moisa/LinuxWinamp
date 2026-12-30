"""Winamp Modern LCD modes, separate from the large visualization drawer."""

from functools import partial

from PyQt6.QtGui import QColor, QPen
from PyQt6.QtWidgets import QMenu

from modern_art import blit, color
from skin_render import polygon

MODES = ("spectrum", "waveform", "vu", "off")

_LABELS = {
    "en": "Spectrum Analyzer|Oscilloscope|VU Meter|Disabled|Show Peaks|Thin Bands|Beat Visualization",
    "ro": "Analizor de spectru|Osciloscop|Vumetru|Dezactivat|Arată vârfurile|Benzi subțiri|Vizualizare ritm",
    "de": "Spektrumanalysator|Oszilloskop|VU-Meter|Deaktiviert|Spitzen anzeigen|Dünne Balken|Beat-Visualisierung",
    "es": "Analizador de espectro|Osciloscopio|Vúmetro|Desactivado|Mostrar picos|Barras finas|Visualización del ritmo",
    "fr": "Analyseur de spectre|Oscilloscope|VU-mètre|Désactivé|Afficher les crêtes|Barres fines|Visualisation du rythme",
    "it": "Analizzatore di spettro|Oscilloscopio|VU meter|Disattivato|Mostra picchi|Barre sottili|Visualizzazione ritmo",
    "pt": "Analisador de espectro|Osciloscópio|Medidor VU|Desativado|Mostrar picos|Barras finas|Visualização do ritmo",
    "ru": "Анализатор спектра|Осциллограф|Индикатор уровня|Отключено|Показывать пики|Тонкие полосы|Визуализация ритма",
    "zh": "频谱分析仪|示波器|音量表|禁用|显示峰值|细条|节拍可视化",
    "ja": "スペクトラムアナライザー|オシロスコープ|VUメーター|無効|ピークを表示|細いバー|ビート表示",
    "ar": "محلل الطيف|راسم الذبذبات|مقياس مستوى الصوت|معطل|إظهار القمم|أشرطة رفيعة|عرض الإيقاع",
    "hi": "स्पेक्ट्रम विश्लेषक|ऑसिलोस्कोप|VU मीटर|बंद|शिखर दिखाएँ|पतली पट्टियाँ|ताल का प्रदर्शन",
}


def mode(panel):
    name = panel.s["modern_lcd"]
    if name == "sync":
        return "waveform" if panel.w.scope.waveform else "spectrum"
    return name


def has_beat(panel):
    return panel.logical_width - 49 > 480


def beat_x(panel):
    return 5 + (panel.logical_width - 49 - 60) // 2


def select(panel, name):
    if name not in MODES:
        return
    # Keep the large drawer playing when just the LCD is switched off or
    # monitoring stereo. The two shared modes retain their keyboard shortcuts.
    panel.s["modern_lcd"] = "sync" if name in MODES[:2] else name
    if name in MODES[:2] and (name == "waveform") != panel.w.scope.waveform:
        panel.w.toggle_visual()
    else:
        panel.w.dirty()
        panel.w.update_visuals()
    panel.update()


def cycle(panel):
    select(panel, MODES[(MODES.index(mode(panel)) + 1) % len(MODES)])


def toggle(panel, key):
    panel.w.option(key, not panel.s[key])
    panel.update()


def description(panel, name):
    names = _LABELS[panel.s["lang"]].split("|")
    if name == "Beat":
        return names[-1]
    return (
        names[MODES.index(mode(panel))] + " → " + names[(MODES.index(mode(panel)) + 1) % len(MODES)]
    )


def menu(panel):
    from classic import action

    popup = QMenu(panel.window())
    names = _LABELS[panel.s["lang"]].split("|")
    for idx in (3, 0, 1, 2):
        name = MODES[idx]
        action(popup, names[idx], partial(select, panel, name), mode(panel) == name)
    popup.addSeparator()
    for i, key in enumerate(("modern_peaks", "modern_thin", "modern_beat"), 4):
        action(popup, names[i], partial(toggle, panel, key), panel.s[key])
    panel.w.exec_menu(popup)


def controls(panel):
    panel.control("LCD", panel.logical_width - 140, 50, 86, 31, partial(cycle, panel))
    if has_beat(panel):
        panel.control("Beat", beat_x(panel), 49, 167, 31, partial(toggle, panel, "modern_beat"))


def beat(panel):
    p, scope, x = panel.p, panel.w.scope, beat_x(panel)
    for i, side in enumerate(("left", "right")):
        level = scope.levels[i] if scope.live and panel.s["modern_beat"] else 0
        # The 15 frames have a 50px stride. Only their top 31px belong
        # above the song ticker. The rest is transparent padding.
        blit(p, f"player/beat_{side}.png", x + 5 + 81 * i, 49, 0, round(14 * level) * 50, 76, 31)
    blit(p, "player/beat_textoverlay.png", x, 49)
    blit(p, "player/beat_displayoverlay.png", x, 49)


def draw(panel):
    p, scope = panel.p, panel.w.scope
    x = panel.logical_width - 144
    blit(p, "player/visualization_background.png", x + 4, 50, 0, 0, 85, 33)
    ink = QColor(
        color(p.modern_groups, "DisplayVis", "#ffffff")
        if p.modern_groups or not panel.w.colors
        else panel.w.colors[2]
    )
    name = mode(panel)
    if name == "waveform":
        samples = scope.wave
        if scope.live and len(samples):
            p.setPen(QPen(ink, 1))
            p.drawPolyline(
                polygon(
                    (x + 10 + i, 63 - 12 * samples[i * len(samples) // 72] / 32768)
                    for i in range(72)
                )
            )
        else:
            p.fillRect(x + 10, 63, 72, 1, ink)
    elif name == "vu" and scope.live:
        # Each horizontal scanline is one complete frame, not one row of
        # a single picture. Do not interpolate it with adjacent levels.
        for i, y in enumerate((51, 65)):
            for sheet, levels in (("vu", scope.levels), ("vupeaks", scope.held_levels)):
                if sheet == "vupeaks" and not panel.s["modern_peaks"]:
                    continue
                blit(
                    p, "player/" + sheet + ".png", x + 10, y, 0, round(72 * levels[i]), 72, 1, dh=11
                )
    elif name == "spectrum":
        step = 1 if panel.s["modern_thin"] else 2
        for i in range(0, 48, step):
            left = x + 10 + i * 72 // 48
            level = max(scope.data[i : i + step]) if scope.live else 0
            h = 1 + 2 * round(12 * level)
            p.fillRect(left, 76 - h, step, h, ink)
            if panel.s["modern_peaks"] and scope.live:
                peak = max(scope.held_bands[i : i + step])
                p.fillRect(left, 75 - 2 * round(12 * peak), step, 1, ink)
    # Keep the dot grid in phase with the left edge at odd and even widths.
    blit(p, "player/visualization_overlay.png", x, 50, panel.logical_width % 2, 0, 85, 33)
