#!/usr/bin/python3
"""Long playback test with a temporary profile, a silent sink and real-time clocks."""

import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path


def mixed_queue(root, demo):
    """Keep the original demo intact and exercise fresh decoders at every transition."""
    paths = []
    for i, fmt in enumerate(("mp3", "flac", "ogg", "m4a", "opus", "wma", "wv", "wav", "mp4")):
        path = root / ("sample." + fmt)
        args = ["ffmpeg", "-nostdin", "-v", "error", "-i", demo]
        if fmt == "mp4":
            args += [
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=320x180:rate=25",
                "-map",
                "1:v",
                "-map",
                "0:a",
                "-c:v",
                "mpeg4",
            ]
        else:
            args += ["-vn"]
        rate = 48000 if fmt == "opus" or i % 2 else 44100
        args += [
            "-t",
            "5",
            "-threads",
            "1",
            "-ac",
            str(1 + i % 2),
            "-ar",
            str(rate),
            "-metadata",
            "REPLAYGAIN_TRACK_GAIN=-4 dB",
            str(path),
        ]
        subprocess.run(args, timeout=15, check=True)
        paths.append(str(path))
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument(
        "--mixed", action="store_true", help="Cycle nine formats with pauses and seeks"
    )
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("--seconds must be positive")
    with tempfile.TemporaryDirectory(prefix="linuxwinamp-soak-") as temp:
        os.environ.update(
            QT_QPA_PLATFORM="offscreen", LINUXWINAMP_TEST_SINK="1", XDG_CONFIG_HOME=temp
        )
        from PyQt6.QtCore import QTimer

        from linuxwinamp import Window, application
        from media import DEMO

        queue = mixed_queue(Path(temp), DEMO) if args.mixed else [DEMO, DEMO]
        app = application()
        w = Window()
        app.aboutToQuit.connect(w.shutdown)
        w.show()
        w.queue[:] = queue
        w.option("repeat", "Playlist")
        w.option("fade", 1 if args.mixed else 2)
        if args.mixed:
            w.option("replaygain", "Track")
        start = time.monotonic()
        last_change = start
        last_report = start
        previous = None
        errors = []
        w.engine.error.connect(errors.append)
        w.engine.unplayable.connect(errors.append)
        paused = sought = 0
        stats = {"pauses": 0, "seeks": 0}

        def seeked(_position):
            stats["seeks"] += 1

        w.engine.seeked.connect(seeked)
        w.play()

        def exercise():
            nonlocal paused, sought
            engine = w.engine
            if engine.state == "Paused":
                w.play()
            elif engine.outgoing and paused != w.serial and engine.position > 0.1:
                w.toggle()
                paused = w.serial
                stats["pauses"] += 1
            elif engine.duration > 3 and engine.position > 1.5 and sought != w.serial:
                before = stats["seeks"]
                engine.seek(2.5)
                sought = w.serial
                if stats["seeks"] == before:
                    errors.append(f"Seek rejected at track {w.serial}")
            decks = (engine.current, engine.outgoing)
            level = sum(deck.master.props.amplification for deck in decks if deck)
            if level > w.s["volume"] / 100 + 1e-5:
                errors.append(f"Master level exceeded at track {w.serial}")

        def check():
            nonlocal last_change, previous, last_report
            now = time.monotonic()
            if args.mixed:
                exercise()
            current = (w.serial, w.engine.position)
            if current != previous:
                last_change = now
            if now - last_change > 8:
                errors.append("No progress for eight seconds")
            done = now - start >= args.seconds
            if not previous or now - last_report >= 60 or done or errors:
                rss = (
                    Path("/proc/self/status").read_text().split("VmRSS:")[1].splitlines()[0].strip()
                )
                print(
                    json.dumps(
                        {
                            "time": time.strftime("%FT%T%z"),
                            "seconds": round(now - start),
                            "tracks": w.serial,
                            "format": w.info()["fmt"],
                            **(stats if args.mixed else {}),
                            "position": round(w.engine.position, 2),
                            "state": w.engine.state,
                            "rss": rss,
                            "fds": len(os.listdir("/proc/self/fd")),
                            "errors": errors,
                            "done": done,
                        }
                    ),
                    flush=True,
                )
                last_report = now
            previous = current
            if errors or done:
                app.exit(int(bool(errors)))

        timer = QTimer()
        timer.timeout.connect(check)
        timer.start(250 if args.mixed else 1000)
        return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
