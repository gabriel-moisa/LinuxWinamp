#!/usr/bin/python3
"""Long playback test with a temporary profile, a silent sink and real-time clocks."""

import argparse
import json
import os
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

MIXED_FORMATS = ("mp3", "flac", "ogg", "m4a", "opus", "wma", "wv", "wav", "mp4")


def demo_encoder_options(fmt):
    # FFmpeg 9 can pass the demo MP3's short first frame to WavPack,
    # below its minimum block size. Use a fixed encoder block instead.
    return ["-frame_size", "1024"] if fmt == "wv" else []


def mixed_queue(root, demo):
    """Keep the original demo intact and exercise fresh decoders at every transition."""
    paths = []
    for i, fmt in enumerate(MIXED_FORMATS):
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
            *demo_encoder_options(fmt),
            str(path),
        ]
        subprocess.run(args, timeout=15, check=True)
        paths.append(str(path))
    return paths


def switch_view(w, mode, skin):
    """Exercise UI transitions without recreating the current decoder."""
    deck = w.engine.current
    if mode == "normal":
        if w.desk:
            w.desk.dock()
            w.set_skin("")
        if w.compact:
            w.toggle_compact()
        w.set_transparency(0)
        w.reveal()
    elif mode == "hidden":
        w.hide()
    elif mode == "compact":
        w.toggle_compact()
        w.reveal()
    elif mode == "transparent":
        w.toggle_compact()
        w.toggle_visual()
        w.set_transparency(35)
    elif mode == "classic":
        if not w.desk or w.desk.skin.path != skin:
            w.set_skin(skin, startup=True)
        if not w.desk or w.desk.skin.path != skin:
            raise ValueError(f"Unable to load skin {skin}")
        w.desk.change("skin_scale", 125)
    elif mode == "shaded":
        w.desk.shade("main")
    elif mode == "detached":
        w.desk.shade("main")
        w.desk.detach("eq")
        w.desk.change("skin_scale", 175)
    elif mode == "minimized":
        w.showMinimized()
    if w.engine.current is not deck:
        raise RuntimeError(f"Changing the view to {mode} replaced the decoder")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=120)
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--mixed", action="store_true", help="Cycle nine formats with pauses and seeks"
    )
    source.add_argument("--icy", action="store_true", help="Loopback ICY radio with disconnects")
    source.add_argument("--hls", action="store_true", help="Live HLS with brief HTTP outages")
    views = parser.add_mutually_exclusive_group()
    views.add_argument("--background", action="store_true", help="Keep the player hidden")
    views.add_argument(
        "--cycle-ui",
        type=int,
        metavar="SECONDS",
        help="Change display mode every SECONDS during playback",
    )
    parser.add_argument("--skin", type=Path, help="Local .wsz to include in the test")
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("--seconds must be positive")
    if args.cycle_ui is not None and args.cycle_ui <= 0:
        parser.error("--cycle-ui must be positive")
    if args.skin and not args.skin.is_file():
        parser.error("--skin must be a readable file")
    skin = str(args.skin.resolve()) if args.skin else ""
    modes = ["normal", "hidden", "compact", "transparent"]
    if skin:
        modes.extend(["classic", "shaded", "detached"])
    modes.append("minimized")
    with tempfile.TemporaryDirectory(prefix="linuxwinamp-soak-") as temp, ExitStack() as fixtures:
        os.environ.update(
            QT_QPA_PLATFORM="offscreen",
            LINUXWINAMP_TEST_SINK="1",
            HOME=temp,
            XDG_CONFIG_HOME=temp,
            XDG_DATA_HOME=temp + "/data",
            XDG_STATE_HOME=temp + "/state",
            XDG_CACHE_HOME=temp + "/cache",
            XDG_RUNTIME_DIR=temp,
            GSETTINGS_BACKEND="memory",
            GIO_USE_VFS="local",
        )
        from PyQt6.QtCore import Qt, QTimer

        from linuxwinamp import Window, application, run_player
        from media import DEMO

        radio = args.hls or args.icy
        radio_stats = {}
        if radio:
            from soak_stream import stream

            station = stream(Path(temp) / "radio", DEMO, args.hls, radio_stats)
            queue = [fixtures.enter_context(station)]
        else:
            queue = mixed_queue(Path(temp), DEMO) if args.mixed else [DEMO, DEMO]
        app = application()
        w = Window()
        w.show()
        if args.cycle_ui:
            switch_view(w, "normal", skin)
        if skin and not args.cycle_ui:
            switch_view(w, "classic", skin)
        if args.background:
            w.hide()
        w.queue[:] = queue
        w.option("repeat", "None" if radio else "Playlist")
        w.option("fade", 1 if args.mixed else 2)
        if args.mixed:
            w.option("replaygain", "Track")
        start = time.monotonic()
        last_tick = start
        last_cpu, last_gui = time.process_time(), time.thread_time()
        max_delay = 0
        interval = 0.25 if radio or args.mixed or args.cycle_ui else 1
        changes = 0
        mode = "hidden" if args.background else "classic" if w.desk else "normal"
        last_change = start
        last_report = start
        previous = None
        errors = []
        # A modal error would otherwise leave an unattended test blocked.
        w.error = errors.append
        w.engine.unplayable.connect(errors.append)
        if radio:
            w.option("reconnect", True)
            radio_stats["recoveries"] = 0
            radio_stats["titles"] = 0
            if args.icy:
                radio_stats["title_resets"] = 0
            last_title = ""

            def title_changed():
                nonlocal last_title
                info = w.now_info()
                title = info["title"]
                if title.startswith("Piesă ") and title != last_title:
                    radio_stats["titles"] += 1
                elif (
                    args.icy
                    and title == "LinuxWinamp test"
                    and last_title in ("Piesă 2", "Piesă 6")
                ):
                    if info.get("artist"):
                        errors.append("Previous artist still shown during station break")
                    radio_stats["title_resets"] += 1
                last_title = title

            w.engine.stream.connect(title_changed)
        recovering = False
        paused = sought = 0
        stats = {"pauses": 0, "seeks": 0, "formats": []}

        def seeked(_position):
            stats["seeks"] += 1

        w.engine.seeked.connect(seeked)
        w.play()

        def exercise():
            nonlocal paused, sought
            engine = w.engine
            if engine.current and engine.state == "Playing" and engine.position > 0:
                fmt = Path(engine.current.src).suffix[1:].lower()
                if fmt not in stats["formats"]:
                    stats["formats"].append(fmt)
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
            nonlocal last_change, previous, last_report, recovering
            nonlocal last_tick, last_cpu, last_gui, max_delay, changes, mode
            now = time.monotonic()
            max_delay = max(max_delay, now - last_tick - interval)
            last_tick = now
            if args.cycle_ui and now - start >= (changes + 1) * args.cycle_ui:
                changes += 1
                mode = modes[changes % len(modes)]
                try:
                    switch_view(w, mode, skin)
                except (ValueError, RuntimeError) as exc:
                    errors.append(f"{mode}: {exc}")
            if args.mixed:
                exercise()
            current = (w.serial, w.engine.position)
            if current != previous:
                last_change = now
            limit = 20 if radio else 8
            if now - last_change > limit:
                errors.append(f"No progress for {limit} seconds")
            done = now - start >= args.seconds
            if radio:
                if w.engine.state != "Playing":
                    errors.append("Radio playback stopped")
                if w.engine.current is None:
                    recovering = True
                elif recovering and w.engine.position > 0:
                    radio_stats["recoveries"] += 1
                    recovering = False
                if done:
                    # Require playback after the last interruption.
                    done = w.engine.position > 0 and not recovering and now - last_change < 1
                    if args.icy and done:
                        if args.seconds >= 8 and not radio_stats["titles"]:
                            errors.append("No ICY titles received")
                        if args.seconds >= 20 and not radio_stats["title_resets"]:
                            errors.append("No ICY title reset during station break")
            if not previous or now - last_report >= 60 or done or errors:
                cpu, gui = time.process_time(), time.thread_time()
                elapsed = now - last_report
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
                            **radio_stats,
                            "position": round(w.engine.position, 2),
                            "state": w.engine.state,
                            "view": mode,
                            "view_changes": changes,
                            "cpu_pct": round(100 * (cpu - last_cpu) / elapsed, 2),
                            "gui_cpu_pct": round(100 * (gui - last_gui) / elapsed, 2),
                            "max_delay_ms": round(1000 * max_delay, 1),
                            "rss": rss,
                            "fds": len(os.listdir("/proc/self/fd")),
                            "errors": errors,
                            "done": done,
                        }
                    ),
                    flush=True,
                )
                last_report = now
                last_cpu, last_gui = cpu, gui
                max_delay = 0
            previous = current
            if errors or done:
                app.exit(int(bool(errors)))

        timer = QTimer(w)
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        timer.timeout.connect(check)
        timer.start(round(interval * 1000))
        return run_player(app, w)


if __name__ == "__main__":
    raise SystemExit(main())
