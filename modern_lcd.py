"""Winamp Modern LCD modes, separate from the large visualization drawer."""

from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QMenu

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


# Keep the Modern-specific menu in the same twelve languages as the player.
_OPTIONS = {
    "en": "Spectrum Analyzer Options|Oscilloscope Options|VU Meter Options|Thin|Thick|Peak falloff speed|Analyzer falloff speed|Slower|Slow|Moderate|Fast|Faster|Dots|Lines|Solid|Show VU Peaks|Smooth VU Peak Falloff",
    "ro": "Opțiuni analizor de spectru|Opțiuni osciloscop|Opțiuni vumetru|Subțire|Gros|Viteza de coborâre a vârfurilor|Viteza de coborâre a benzilor|Foarte lentă|Lentă|Moderată|Rapidă|Foarte rapidă|Puncte|Linii|Plin|Arată vârfurile vumetrului|Coborâre lină a vârfurilor",
    "de": "Spektrumanalysator-Optionen|Oszilloskop-Optionen|VU-Meter-Optionen|Dünn|Dick|Abfallgeschwindigkeit der Spitzen|Abfallgeschwindigkeit der Balken|Sehr langsam|Langsam|Mittel|Schnell|Sehr schnell|Punkte|Linien|Gefüllt|VU-Spitzen anzeigen|Sanfter Abfall der VU-Spitzen",
    "es": "Opciones del analizador|Opciones del osciloscopio|Opciones del vúmetro|Fino|Grueso|Velocidad de caída de los picos|Velocidad de caída de las barras|Muy lenta|Lenta|Moderada|Rápida|Muy rápida|Puntos|Líneas|Relleno|Mostrar picos del vúmetro|Caída suave de los picos",
    "fr": "Options de l’analyseur|Options de l’oscilloscope|Options du vu-mètre|Fin|Épais|Vitesse de chute des crêtes|Vitesse de chute des barres|Très lente|Lente|Modérée|Rapide|Très rapide|Points|Lignes|Plein|Afficher les crêtes du vu-mètre|Chute progressive des crêtes",
    "it": "Opzioni analizzatore|Opzioni oscilloscopio|Opzioni VU meter|Sottile|Spesso|Velocità di discesa dei picchi|Velocità di discesa delle barre|Molto lenta|Lenta|Moderata|Rapida|Molto rapida|Punti|Linee|Pieno|Mostra picchi VU|Discesa graduale dei picchi",
    "pt": "Opções do analisador|Opções do osciloscópio|Opções do medidor VU|Fino|Grosso|Velocidade de queda dos picos|Velocidade de queda das barras|Muito lenta|Lenta|Moderada|Rápida|Muito rápida|Pontos|Linhas|Preenchido|Mostrar picos VU|Queda suave dos picos",
    "ru": "Параметры анализатора спектра|Параметры осциллографа|Параметры индикатора уровня|Тонкие|Толстые|Скорость спада пиков|Скорость спада полос|Очень медленно|Медленно|Умеренно|Быстро|Очень быстро|Точки|Линии|Заливка|Показывать пики уровня|Плавный спад пиков",
    "zh": "频谱分析仪选项|示波器选项|音量表选项|细|粗|峰值回落速度|频谱回落速度|较慢|慢|中等|快|较快|点|线|实心|显示音量表峰值|平滑回落音量表峰值",
    "ja": "スペクトラムアナライザーの設定|オシロスコープの設定|VUメーターの設定|細い|太い|ピークの下降速度|バーの下降速度|とても遅い|遅い|標準|速い|とても速い|点|線|塗りつぶし|VUピークを表示|VUピークを滑らかに下げる",
    "ar": "خيارات محلل الطيف|خيارات راسم الذبذبات|خيارات مقياس الصوت|رفيع|سميك|سرعة هبوط القمم|سرعة هبوط الأعمدة|بطيئة جدًا|بطيئة|متوسطة|سريعة|سريعة جدًا|نقاط|خطوط|تعبئة|إظهار قمم مستوى الصوت|هبوط سلس للقمم",
    "hi": "स्पेक्ट्रम विश्लेषक विकल्प|ऑसिलोस्कोप विकल्प|VU मीटर विकल्प|पतली|मोटी|शिखर गिरने की गति|पट्टियाँ गिरने की गति|बहुत धीमी|धीमी|मध्यम|तेज़|बहुत तेज़|बिंदु|रेखाएँ|भरा हुआ|VU शिखर दिखाएँ|VU शिखर धीरे गिराएँ",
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
    modifiers = Qt.KeyboardModifier
    if QApplication.keyboardModifiers() == (
        modifiers.ControlModifier | modifiers.AltModifier | modifiers.ShiftModifier
    ):
        # The original visualizer's horizontal flip is local to this session.
        panel.lcd_reverse = not getattr(panel, "lcd_reverse", False)
        panel.update()
        return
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


def menu(panel, owner=None):
    from classic import action

    popup = QMenu(owner or panel.window())
    names = _LABELS[panel.s["lang"]].split("|")
    for idx in (3, 0, 1, 2):
        name = MODES[idx]
        action(popup, names[idx], partial(select, panel, name), mode(panel) == name)
    popup.addSeparator()
    labels = _OPTIONS[panel.s["lang"]].split("|")

    def choices(parent, key, strings, values):
        for text, value in zip(strings, values):
            action(parent, text, partial(panel.w.option, key, value), panel.s[key] == value)

    def speeds(parent, label, key):
        choices(parent.addMenu(label), key, labels[7:12], range(5))

    analyzer = popup.addMenu(labels[0])
    choices(analyzer, "modern_thin", labels[3:5], (True, False))
    analyzer.addSeparator()
    action(analyzer, names[4], partial(toggle, panel, "modern_peaks"), panel.s["modern_peaks"])
    speeds(analyzer, labels[5], "modern_peak_falloff")
    speeds(analyzer, labels[6], "modern_analyzer_falloff")
    choices(
        popup.addMenu(labels[1]), "modern_scope_style", labels[12:15], ("dots", "lines", "solid")
    )
    vu = popup.addMenu(labels[2])
    for text, key in zip(labels[15:], ("modern_vu_peaks", "modern_vu_smooth")):
        action(vu, text, partial(toggle, panel, key), panel.s[key])
    speeds(vu, labels[5], "modern_vu_falloff")
    popup.addSeparator()
    action(popup, names[-1], partial(toggle, panel, "modern_beat"), panel.s["modern_beat"])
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


def analyzer(panel, x, y, width, height):
    """The normal and WindowShade faces share one live set of controls."""
    name = mode(panel)
    if name == "off":
        return
    p = panel.p
    p.save()
    if getattr(panel, "lcd_reverse", False):
        p.translate(2 * x + width, 0)
        p.scale(-1, 1)
    _plot(panel, name, x, y, width, height)
    p.restore()


def _plot(panel, name, x, y, width, height):
    p, scope, style = panel.p, panel.w.scope, panel.s
    groups = getattr(p, "modern_groups", {})
    ink = QColor(
        color(groups, "DisplayVis", "#ffffff")
        if groups or not panel.w.colors
        else panel.w.colors[2]
    )
    if name == "waveform":
        center = y + height // 2
        samples = scope.wave
        if not scope.live or not len(samples):
            p.fillRect(x, center, width, 1, ink)
            return
        points = polygon(
            (x + i, center - (height // 2) * samples[i * len(samples) // width] / 32768)
            for i in range(width)
        )
        p.setPen(QPen(ink, 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        if style["modern_scope_style"] == "dots":
            for point in points:
                p.fillRect(round(point.x()), round(point.y()), 1, 1, ink)
        elif style["modern_scope_style"] == "solid":
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            for point in points:
                edge = round(point.y())
                p.fillRect(round(point.x()), min(center, edge), 1, 1 + abs(center - edge), ink)
        else:
            p.drawPolyline(points)
    elif name == "vu":
        if not scope.live:
            return
        # The source has one 72-pixel scanline per level, stretched vertically.
        bar = (height - 3) // 2
        for i, top in enumerate((y, y + bar + 3)):
            for sheet, levels in (("vu", scope.levels), ("vupeaks", scope.held_levels)):
                if sheet == "vupeaks" and not style["modern_vu_peaks"]:
                    continue
                blit(
                    p,
                    "player/" + sheet + ".png",
                    x,
                    top,
                    0,
                    round(72 * levels[i]),
                    72,
                    1,
                    dw=width,
                    dh=bar,
                )
    else:
        step = 1 if style["modern_thin"] else 2
        count = width * 2 // (3 * step)
        cells = height // 2
        for i in range(count):
            start, end = i * 48 // count, (i + 1) * 48 // count
            left = x + i * width // count
            level = max(scope.data[start:end]) if scope.live else 0
            h = 1 + 2 * round(cells * level)
            p.fillRect(left, y + height - h, step, h, ink)
            if style["modern_peaks"] and scope.live:
                peak = max(scope.held_bands[start:end])
                p.fillRect(left, y + height - 1 - 2 * round(cells * peak), step, 1, ink)


def draw(panel):
    p = panel.p
    x = panel.logical_width - 144
    blit(p, "player/visualization_background.png", x + 4, 50, 0, 0, 85, 33)
    analyzer(panel, x + 10, 51, 72, 25)
    # Keep the dot grid in phase with the left edge at odd and even widths.
    blit(p, "player/visualization_overlay.png", x, 50, panel.logical_width % 2, 0, 85, 33)
