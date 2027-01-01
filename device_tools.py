"""Non-destructive mounted transfers, GIO MTP and explicit optical drive jobs."""

import argparse
import os
import re
import subprocess
import tempfile
from pathlib import Path

import portable

ENCODE = {"flac": "flac", "mp3": "libmp3lame", "wav": "pcm_s16le", "opus": "libopus"}


def convert(path, dest, format, *, cd=False):
    args = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(path.absolute()),
        "-vn",
        "-c:a",
        ENCODE[format],
    ]
    if cd:
        args += ["-ac", "2", "-ar", "44100"]
    subprocess.run([*args, str(dest.absolute())], check=True, timeout=3600)


def sync(left, right, apply):
    from media import AUDIO

    a, b = left.resolve(strict=True), right.resolve(strict=True)
    if a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError("Choose two separate directories")
    plans = []
    for src, dst in ((a, b), (b, a)):
        files = [
            str(p)
            for p in src.iterdir()
            if not p.is_symlink() and p.is_file() and p.suffix.lower()[1:] in AUDIO
        ]
        plans.append(portable.preview(str(dst), portable.identity(dst), files))
    for plan in plans:
        report(portable.transfer(plan) if apply else plan)


def report(plan):
    print(plan.path, plan.pending, plan.free)
    for row in plan.items:
        print(row.status, row.name)


def mtp(src, dest, apply):
    from gi.repository import Gio

    if sum(s.startswith("mtp://") for s in (src, dest)) != 1:
        raise ValueError("Use one MTP URI and one local path")

    def file(s):
        return Gio.File.new_for_uri(s) if s.startswith("mtp://") else Gio.File.new_for_path(s)

    source, target = map(file, (src, dest))
    info = source.query_info(
        "standard::type,standard::size", Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None
    )
    if info.get_file_type() != Gio.FileType.REGULAR or target.query_exists(None):
        raise ValueError("Expected a regular source and unused destination")
    print(source.get_basename(), info.get_size(), target.get_basename())
    if apply:
        source.copy(target, Gio.FileCopyFlags.NONE, None, None, None)


def burn(device, files, apply):
    import wave

    if not 1 <= len(files) <= 99:
        raise ValueError("Choose 1–99 tracks")
    with tempfile.TemporaryDirectory() as temp:
        tracks = []
        total = 0
        for i, path in enumerate(files):
            dest = Path(temp) / f"{i + 1:02}.wav"
            convert(path, dest, "wav", cd=True)
            with wave.open(str(dest), "rb") as wav:
                if wav.getnframes() < 4 * 44100:
                    raise ValueError("Audio CD tracks require at least four seconds")
                total += (wav.getnframes() + 587) // 588
            tracks.append(str(dest))
        if total > 80 * 60 * 75:
            raise ValueError("Programme exceeds 80 minutes")
        print(f"{len(tracks)} tracks · {total / 75:.1f} s · {device}")
        if apply:
            subprocess.run(
                ["wodim", "dev=" + device, "-dao", "-audio", "-pad", *tracks], check=True
            )


def rip(device, track, output, format):
    # Stage beside the target so publication can never replace an existing file.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        source = Path(temp) / "track.wav"
        subprocess.run(
            [
                "gst-launch-1.0",
                "-q",
                "cdparanoiasrc",
                "device=" + device,
                f"track={track}",
                "!",
                "audioconvert",
                "!",
                "wavenc",
                "!",
                "filesink",
                "location=track.wav",
            ],
            cwd=temp,
            check=True,
            timeout=7200,
        )
        if format != "wav":
            target = source.with_suffix("." + format)
            convert(source, target, format)
            source = target
        os.link(source, output)


def run(args):
    p = argparse.ArgumentParser(prog="linxamp --device")
    p.add_argument(
        "action", choices=("sync", "transfer", "mtp", "cd-info", "cd-play", "rip", "burn")
    )
    p.add_argument("files", nargs="*")
    p.add_argument("--drive", default="/dev/sr0")
    p.add_argument("--track", type=int, default=1)
    p.add_argument("--format", choices=ENCODE, default="flac")
    p.add_argument("--output", type=Path)
    p.add_argument("--apply", action="store_true", help="perform the previewed copy or CD burn")
    o = p.parse_args(args)
    if not re.fullmatch(r"/dev/(?:sr[0-9]+|cdrom)", o.drive) or not 1 <= o.track <= 99:
        p.error("Expected /dev/srN or /dev/cdrom and track 1–99")
    paths = list(map(Path, o.files))
    if o.action in ("sync", "mtp"):
        if len(paths) != 2:
            p.error("Choose source and destination")
        if o.action == "mtp":
            mtp(*o.files, o.apply)
        else:
            sync(*paths, o.apply)
    elif o.action == "transfer":
        if not paths or not o.output:
            p.error("Choose files and --output DIRECTORY")
        identity = portable.identity(o.output)
        with tempfile.TemporaryDirectory() as temp:
            files = []
            for i, path in enumerate(paths):
                folder = Path(temp) / str(i)
                folder.mkdir()
                dest = folder / (path.stem + "." + o.format)
                convert(path, dest, o.format)
                files.append(str(dest))
            plan = portable.preview(str(o.output), identity, files)
            report(portable.transfer(plan) if o.apply else plan)
    elif o.action == "cd-info":
        subprocess.run(["cd-info", "--cdrom-device=" + o.drive], check=True)
    elif o.action == "cd-play":
        subprocess.run(
            [
                "gst-launch-1.0",
                "-t",
                "cdparanoiasrc",
                "device=" + o.drive,
                f"track={o.track}",
                "!",
                "audioconvert",
                "!",
                "audioresample",
                "!",
                "autoaudiosink",
            ],
            check=True,
        )
    elif o.action == "rip":
        if not o.output or o.output.suffix.lower() != "." + o.format:
            p.error("Choose a matching --format and --output FILE")
        rip(o.drive, o.track, o.output, o.format)
    else:
        burn(o.drive, paths, o.apply)
