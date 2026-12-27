#!/usr/bin/python3
"""Long playback test with a temporary profile, a silent sink and real-time clocks."""

import argparse
import json
import os
import tempfile
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("--seconds must be positive")
    with tempfile.TemporaryDirectory(prefix="unda-soak-") as temp:
        os.environ.update(QT_QPA_PLATFORM="offscreen", UNDA_TEST_SINK="1", XDG_CONFIG_HOME=temp)
        from PyQt6.QtCore import QTimer

        from media import DEMO
        from unda import Window, application

        app = application()
        w = Window()
        app.aboutToQuit.connect(w.shutdown)
        w.show()
        w.queue.append(DEMO)
        w.option("repeat", "Playlist")
        w.option("fade", 2)
        start = time.monotonic()
        last_change = start
        last_report = start
        previous = None
        errors = []
        w.engine.error.connect(errors.append)
        w.play()

        def check():
            nonlocal last_change, previous, last_report
            now = time.monotonic()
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
        timer.start(1000)
        return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
