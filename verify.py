#!/usr/bin/python3
"""Run the LinuxWinamp release checks, keeping separate logs for each test."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import signal
import sys
import tempfile
from pathlib import Path

from launcher import VERSION
from soak import MIXED_FORMATS

ROOT = Path(__file__).resolve().parent


def playback_checks(skin):
    yield "normal", 120, []
    yield "icy", 120, ["--icy"]
    yield "hls", 120, ["--hls"]
    yield "mixed", 600, ["--mixed"]
    yield "background", 600, ["--mixed", "--background"]
    cycle = ["--mixed", "--cycle-ui", "20"]
    yield "cycle", 600, cycle
    if skin:
        yield "classic", 600, [*cycle, "--skin", str(skin)]


def check_playback(log, seconds, options):
    # Qt diagnostics may follow the final record even on a clean shutdown.
    line = next((s for s in reversed(log.splitlines()) if s.startswith("{")), "")
    report = json.loads(line)
    if not isinstance(report, dict) or report.get("done") is not True or report.get("errors") != []:
        raise ValueError("Missing or unsuccessful final playback report")
    if report["seconds"] < seconds:
        raise ValueError("Playback ended too early")
    if "--mixed" in options:
        missing = set(MIXED_FORMATS).difference(report["formats"])
        if missing:
            raise ValueError(f"No playback for {sorted(missing)}")
        if not report["pauses"] or not report["seeks"]:
            raise ValueError("Missing pauses or seeks")
    elif report["state"] != "Playing" or not report["position"]:
        raise ValueError("Playback did not resume")
    if "--background" in options and report["view"] != "hidden":
        raise ValueError("Player did not stay hidden")
    if "--cycle-ui" in options:
        period = int(options[options.index("--cycle-ui") + 1])
        if report["view_changes"] < seconds // period:
            raise ValueError("Missing view changes")
    if "--icy" in options or "--hls" in options:
        if not report["http_503"]:
            raise ValueError("No simulated HTTP outage")
        # HLS may recover internally. ICY must start a new connection.
        if "--icy" in options and not (
            report["disconnects"] and report["responses"] > report["disconnects"]
        ):
            raise ValueError("Missing ICY reconnection")
    elif report["tracks"] < 2:
        raise ValueError("No track transition")


async def run(folder, name, command, timeout=180, validate=None):
    path = folder / f"{name}.log"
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
    except (OSError, ValueError, TypeError, KeyError, TimeoutError) as error:
        print(f"FAIL {name} ({str(error) or type(error).__name__}) — {path}", flush=True)
        return False
    print(f"PASS {name}", flush=True)
    return True


def check_suite(log):
    if not re.search(r"^Ran [1-9]\d* tests? in .+\n\s*OK$", log, re.MULTILINE):
        raise ValueError("Missing unit test results or skipped tests")


def check_package(package):
    with package.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if package.with_suffix(".deb.sha256").read_bytes() != f"{digest}  {package.name}\n".encode():
        raise ValueError(f"Incorrect SHA-256 file for {package.name}")


async def desktop_checks(folder, xfce, skin):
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
    parser.add_argument("--skin", type=Path, help="Also test classic windows with a local .wsz")
    parser.add_argument(
        "--xfce", action="store_true", help="Also test Xfwm and the Xfce panel on Xvfb"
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
        desktop_checks(folder, args.xfce, skin),
        *(playback(folder, *check) for check in playback_checks(skin)),
    )
    print("All checks passed." if all(results) else f"Verification failed. See {folder}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
