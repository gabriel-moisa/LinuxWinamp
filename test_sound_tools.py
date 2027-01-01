import subprocess
from unittest.mock import patch

from PyQt6.QtTest import QTest

import sound_tools
from media import DEMO
from state import snapshot, validate
from test_album_playback import write_track
from test_linxamp import WindowCase, wait_for


class TestDSP(WindowCase):
    def test_graph(self):
        w = self.w
        w.s["dsp"].update(
            tempo=1.1,
            pitch=2,
            reverb=20,
            width=1.5,
            compression=25,
            gain=2,
            bands=[1] * 31,
            format="S24LE",
            rate=96000,
        )
        with patch.object(w, "accept_dialog", return_value=True):
            sound_tools.edit(w)
        w.queue[:] = [DEMO]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.15)
        audio = w.engine.current.audio
        self.assertEqual(audio.get_by_name("thirds").get_child_by_index(5).props.gain, 1)
        self.assertEqual(audio.get_by_name("parametric").get_child_by_index(0).props.gain, 2)
        caps = (
            audio.get_by_name("test-output")
            .get_static_pad("sink")
            .get_current_caps()
            .get_structure(0)
        )
        self.assertEqual(caps.get_string("format"), "S24LE")
        self.assertEqual(caps.get_int("rate")[1], 96000)
        self.assertEqual(validate(snapshot(w.s))["dsp"], w.s["dsp"])

    def test_chapters_loop_sleep(self):
        w = self.w
        path = self.root / "file.wav"
        write_track(path, 0, 144000, 48000)
        path.with_suffix(".cue").write_text(
            'FILE "file.wav" WAVE\nTRACK 01 AUDIO\n TITLE "First"\n INDEX 01 00:01:30\n'
        )
        self.assertEqual(sound_tools.chapters(str(path)), [(1.4, "01 First")])
        w.queue[:] = [str(path)]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        w.loop_points = (0.1, 0.5)
        QTest.qWait(900)
        self.assertLess(w.engine.position, 0.8)
        w.sleep_timer.start(1)
        wait_for(lambda: w.engine.state == "Stopped")

    def test_lossy_handoffs(self):
        w = self.w
        source = self.root / "source.wav"
        write_track(source, 0, 48000, 48000)
        w.s.update(gapless=True, fade=0, repeat="None")
        for fmt in ("mp3", "ogg", "opus", "m4a", "aac"):
            with self.subTest(fmt=fmt):
                target = source.with_suffix("." + fmt)
                subprocess.run(["ffmpeg", "-v", "error", "-i", source, target], check=True)
                w.queue[:] = [str(target)] * 2
                w.start(0)
                deck = w.engine.current
                self.assertIsNotNone(deck.album)
                wait_for(lambda: w.index == 1, timeout=4000)
                self.assertIs(w.engine.current, deck)
                w.engine.stop()

    def test_direct_pcm_explicit_hardware_only(self):
        path = self.root / "source.wav"
        write_track(path, 0, 4800, 48000)
        with patch("os.execvp") as execute:
            with self.assertRaises(ValueError):
                sound_tools.direct_pcm(["default", str(path)])
            execute.assert_not_called()
            sound_tools.direct_pcm(["hw:0,1", str(path)])
            self.assertIn("--disable-softvol", execute.call_args.args[1])
