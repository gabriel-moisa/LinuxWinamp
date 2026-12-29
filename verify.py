#!/usr/bin/python3
"""Run the LinuxWinamp release checks, keeping separate logs for each test."""

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import signal
import sys
import tempfile
import time
from pathlib import Path

from launcher import VERSION
from soak import MIXED_FORMATS

ROOT = Path(__file__).resolve().parent


def playback_checks(skin, *, quick=False):
    # Keep all 30 view changes while shortening the mixed playback runs.
    duration, period = (120, 4) if quick else (600, 20)
    yield "normal", 120, []
    yield "icy", 120, ["--icy"]
    yield "hls", 120, ["--hls"]
    yield "mixed", duration, ["--mixed"]
    yield "background", duration, ["--mixed", "--background"]
    cycle = ["--mixed", "--cycle-ui", str(period)]
    yield "cycle", duration, cycle
    if skin:
        yield "classic", duration, [*cycle, "--skin", str(skin)]


def check_playback(log, seconds, options):
    # Qt diagnostics may follow the final record even on a clean shutdown.
    line = next((s for s in reversed(log.splitlines()) if s.startswith("{")), "")
    report = json.loads(line)
    if not isinstance(report, dict) or report.get("done") is not True or report.get("errors") != []:
        raise ValueError("Missing or unsuccessful final playback report")

    def count(key):
        value = report.get(key)
        if type(value) is not int or value < 0:
            raise ValueError(f"Invalid or missing playback count for {key}")
        return value

    if count("seconds") < seconds:
        raise ValueError("Playback ended too early")
    if "--mixed" in options:
        formats = report.get("formats")
        if not isinstance(formats, list) or not all(isinstance(fmt, str) for fmt in formats):
            raise ValueError("Invalid or missing list of played formats")
        missing = set(MIXED_FORMATS).difference(formats)
        if missing:
            raise ValueError(f"No playback for {sorted(missing)}")
        if not count("pauses") or not count("seeks"):
            raise ValueError("Missing pauses or seeks")
    else:
        position = report.get("position")
        if (
            report.get("state") != "Playing"
            or type(position) not in (int, float)
            or position <= 0
            or (isinstance(position, float) and not math.isfinite(position))
        ):
            raise ValueError("Playback did not resume")
    if "--background" in options and report.get("view") != "hidden":
        raise ValueError("Player did not stay hidden")
    if "--cycle-ui" in options:
        period = int(options[options.index("--cycle-ui") + 1])
        if count("view_changes") < seconds // period:
            raise ValueError("Missing view changes")
    if "--icy" in options or "--hls" in options:
        if not count("http_503"):
            raise ValueError("No simulated HTTP outage")
        # HLS may recover internally. ICY must start a new connection.
        if "--icy" in options:
            if not count("disconnects") or count("responses") <= count("disconnects"):
                raise ValueError("Missing ICY reconnection")
            if seconds >= 20 and not (count("titles") and count("title_resets")):
                raise ValueError("Missing ICY title or station break")
    elif count("tracks") < 2:
        raise ValueError("No track transition")


async def run(folder, name, command, timeout=180, validate=None):
    path = folder / f"{name}.log"
    started = time.monotonic()
    reason = ""
    try:
        with path.open("wb") as log:
            process = await asyncio.create_subprocess_exec(
                *command, cwd=ROOT, stdout=log, stderr=log, start_new_session=True
            )
            try:
                code = await asyncio.wait_for(process.wait(), timeout)
            finally:
                if process.returncode is None:
                    # Terminate any child player, private bus and ffmpeg process too.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    await process.wait()
        if code:
            raise ValueError(f"exit {code}")
        if validate:
            validate(path.read_text(errors="replace"))
    except TimeoutError:
        reason = f"timeout after {timeout:g}s"
    except OSError as error:
        reason = error.strerror or type(error).__name__
    except (ValueError, TypeError, KeyError) as error:
        reason = str(error) or type(error).__name__
    elapsed = round(time.monotonic() - started, 3)
    status = "FAIL" if reason else "PASS"
    details = f" — {reason} — {path}" if reason else ""
    print(f"{status} {name} ({elapsed:g}s){details}", flush=True)
    # A completed check remains available if a later one is interrupted. All
    # writes run on the event loop, with no await between open and close.
    result = {
        "name": name,
        "status": status,
        "seconds": elapsed,
        "reason": reason,
        "log": path.name,
    }
    try:
        with (folder / "results.jsonl").open("a", encoding="utf-8") as results:
            print(json.dumps(result), file=results)
    except OSError as error:
        print(f"FAIL saving results for {name} — {error}", flush=True)
        return False
    return not reason


def check_suite(log):
    results = re.split(r"^Ran ", log, flags=re.MULTILINE)
    if len(results) != 2 or not re.match(
        r"[1-9]\d* tests? in \d+(?:\.\d+)?s\n\s*OK$", results[-1], re.MULTILINE
    ):
        raise ValueError("Missing unit test results or skipped tests")


def check_package(package):
    with package.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if package.with_suffix(".deb.sha256").read_bytes() != f"{digest}  {package.name}\n".encode():
        raise ValueError(f"Incorrect SHA-256 file for {package.name}")


async def desktop_checks(folder, xfce, skin, pipewire=False):
    results = [
        await run(
            folder,
            "unit",
            [sys.executable, "-m", "unittest", "discover", "-v"],
            timeout=600,
            validate=check_suite,
        )
    ]
    for name in ("test-install.sh", "test-mpris.sh", "test-tray.py"):
        results.append(await run(folder, name, [f"./{name}"]))
    if xfce:
        command = ["./test-xfce.sh"]
        if skin:
            command.append(skin)
        results.append(await run(folder, "xfce", command))
    if pipewire:
        results.append(await run(folder, "pipewire", ["./test-pipewire.sh"], timeout=60))
    # Use a fresh destination so an old .deb can never make a failed build pass.
    package = folder / f"linuxwinamp_{VERSION}_all.deb"
    if not await run(
        folder,
        "build",
        ["./packaging/build-deb.sh", folder],
        validate=lambda _: check_package(package),
    ):
        return False
    results.append(await run(folder, "deb", ["./packaging/test-deb.sh", package]))
    return all(results)


async def playback(folder, name, seconds, options):
    return await run(
        folder,
        name,
        ["dbus-run-session", "--", "./soak.py", "--seconds", str(seconds), *options],
        timeout=seconds + 90,
        validate=lambda log: check_playback(log, seconds, options),
    )


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quick", action="store_true", help="Run each playback scenario for two minutes"
    )
    parser.add_argument("--skin", type=Path, help="Also test classic windows with a local .wsz")
    parser.add_argument(
        "--xfce", action="store_true", help="Also test Xfwm and the Xfce panel on Xvfb"
    )
    parser.add_argument(
        "--pipewire", action="store_true", help="Measure the signal in a private PipeWire session"
    )
    args = parser.parse_args()
    skin = args.skin.resolve() if args.skin else None
    if skin and not skin.is_file():
        parser.error("--skin must name a local file")
    build = ROOT / ".build"
    build.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="verify-", dir=build))
    print(f"LinuxWinamp {VERSION} · Logs in {folder}", flush=True)
    results = await asyncio.gather(
        desktop_checks(folder, args.xfce, skin, pipewire=args.pipewire),
        *(playback(folder, *check) for check in playback_checks(skin, quick=args.quick)),
    )
    print("All checks passed." if all(results) else f"Verification failed. See {folder}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
