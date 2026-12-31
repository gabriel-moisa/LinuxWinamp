"""Audio output and album transition controls for the Playback page."""

from PyQt6.QtWidgets import QCheckBox, QComboBox

from audio_output import BUFFER_MS


def audio_controls(w, form, fade):
    """Keep the saved gapless choice while the crossfade takes precedence."""
    gapless = QCheckBox(w.t("Gapless playback"))
    gapless.setObjectName("gapless")
    gapless.setToolTip(w.t("Play consecutive local tracks without a gap when crossfade is off."))
    gapless.setChecked(w.s["gapless"])
    gapless.setEnabled(not fade.value())
    fade.valueChanged.connect(lambda seconds: gapless.setEnabled(not seconds))
    mono = QCheckBox(w.t("Mono output"))
    mono.setObjectName("mono")
    mono.setChecked(w.s["mono"])
    output = QComboBox()
    output.setObjectName("outputBuffer")
    output.setToolTip(w.t("Apply to the next output stream on supported devices."))
    for ms in BUFFER_MS:
        output.addItem(f"{ms} ms" if ms else w.t("System default"), ms)
    output.setCurrentIndex(max(0, output.findData(w.s["output_buffer"])))
    form.addRow(gapless)
    form.addRow(mono)
    form.addRow(w.t("Output buffer"), output)

    def values():
        return {
            "gapless": gapless.isChecked(),
            "mono": mono.isChecked(),
            "output_buffer": output.currentData(),
        }

    return values
