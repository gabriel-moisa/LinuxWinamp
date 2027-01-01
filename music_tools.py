"""Opt-in local library analysis, playlist generation and metadata lookups."""

import argparse
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from array import array
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

from playlists import web


class Lyrics:
    def __init__(self, path):
        with path.open("rb") as stream:
            data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError("Oversized LRC")
        text = data.decode("utf-8-sig")
        offset = re.search(r"(?i)\[offset:([+-]?\d{1,8})\]", text)
        delta = int(offset[1]) / 1000 if offset else 0
        stamps = re.compile(r"\[(\d{1,4}):([0-5]\d(?:\.\d{1,3})?)\]")
        entries = defaultdict(list)
        for line in text.splitlines():
            words = stamps.sub("", line).strip()[:500]
            for minutes, seconds in stamps.findall(line):
                entries[int(minutes) * 60 + float(seconds) - delta].append(words)
        self.times = sorted(entries)
        self.lines = ["\n".join(entries[t])[:1000] for t in self.times]

    def at(self, pos):
        index = bisect_right(self.times, pos) - 1
        return self.lines[index] if index >= 0 else ""


def show_lyrics(w):
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtWidgets import QLabel

    if not w.src or web(w.src):
        return
    try:
        lyrics = Lyrics(Path(w.src).with_suffix(".lrc"))
    except (OSError, ValueError) as error:
        w.error(str(error))
        return
    dlg, layout = w.dialog("LRC")
    line = QLabel()
    line.setTextFormat(Qt.TextFormat.PlainText)
    line.setAlignment(Qt.AlignmentFlag.AlignCenter)
    line.setWordWrap(True)
    line.setMinimumHeight(100)
    layout.addWidget(line)
    serial = w.serial
    timer = QTimer(dlg)

    def refresh():
        if w.serial != serial:
            dlg.close()
        else:
            line.setText(lyrics.at(w.engine.position))

    timer.timeout.connect(refresh)
    refresh()
    timer.start(80)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dlg.show()


def decode(path, *output):
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(path),
            "-vn",
            "-t",
            "120",
            *output,
            "pipe:1",
        ],
        timeout=90,
    )


def fingerprint(path):
    return (
        decode(path, "-ac", "1", "-ar", "11025", "-f", "chromaprint", "-fp_format", "base64")
        .decode()
        .strip()
    )


def features(path):
    samples = array("h", decode(path, "-ac", "1", "-ar", "4000", "-f", "s16le"))
    if sys.byteorder != "little":
        samples.byteswap()
    # Positive energy changes in 10 ms windows. Prefer the shortest strong
    # periodicity to reduce half-tempo errors on percussive tracks.
    energy = [sum(map(abs, samples[i : i + 40])) for i in range(0, len(samples) - 39, 40)]
    onsets = [max(0, b - a) for a, b in itertools.pairwise(energy)]
    scores = {lag: sum(a * b for a, b in zip(onsets, onsets[lag:])) for lag in range(30, 101)}
    lag = max(scores, key=scores.get)
    bpm = round(6000 / lag, 1) if scores[lag] else None
    chroma = [0.0] * 12
    # Sparse Goertzel samples over three octaves, bounded even for long files.
    for note in range(36, 72):
        c = 2 * math.cos(2 * math.pi * 440 * 2 ** ((note - 69) / 12) / 4000)
        for i in range(0, len(samples) - 1023, 12000):
            a = b = 0
            for sample in samples[i : i + 1024]:
                a, b = sample + c * a - b, a
            chroma[note % 12] += math.sqrt(max(0, a * a + b * b - c * a * b))
    keys = {}
    for root, name in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]):
        for third, mode in ((3, "m"), (4, "")):
            keys[name + mode] = (
                chroma[root] + 0.8 * chroma[(root + third) % 12] + 0.9 * chroma[(root + 7) % 12]
            )
    return bpm, max(keys, key=keys.get) if any(chroma) else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, data=None, headers=None, *, image=False):
    import launcher

    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    req = urllib.request.Request(
        url,
        data,
        {
            "User-Agent": f"LinxAmp/{launcher.VERSION} (https://github.com/gabriel-moisa/LinxAmp)",
            **(headers or {}),
        },
    )
    # Only public cover artwork may redirect. Never forward service tokens.
    fetch = (
        urllib.request.urlopen
        if image and not headers
        else urllib.request.build_opener(NoRedirect).open
    )
    with fetch(req, timeout=15) as response:
        payload = response.read(4 * 1024 * 1024 + 1)
        if len(payload) > 4 * 1024 * 1024 or not response.geturl().startswith("https://"):
            raise ValueError("Invalid response")
        if image:
            if not payload.startswith(b"\xff\xd8\xff"):
                raise ValueError("Expected JPEG")
            return payload
        return json.loads(payload)


def identify(path, length):
    data = {
        "client": os.environ["ACOUSTID_CLIENT"],
        "duration": round(length),
        "fingerprint": fingerprint(path),
        "meta": "recordings releases",
    }
    result = request("https://api.acoustid.org/v2/lookup", urllib.parse.urlencode(data).encode())
    if result.get("status") != "ok":
        raise ValueError("AcoustID lookup failed")
    return result.get("results", [])


def scrobble(service, info, timestamp):
    meta = {"artist_name": info["artist"], "track_name": info["title"]}
    if info.get("album"):
        meta["release_name"] = info["album"]
    if service == "listenbrainz":
        payload = {
            "listen_type": "single",
            "payload": [{"listened_at": timestamp, "track_metadata": meta}],
        }
        return request(
            "https://api.listenbrainz.org/1/submit-listens",
            json.dumps(payload).encode(),
            {
                "Authorization": "Token " + os.environ["LISTENBRAINZ_TOKEN"],
                "Content-Type": "application/json",
            },
        )
    if service != "lastfm":
        raise ValueError("Unknown service")
    fields = {
        "method": "track.scrobble",
        "artist": info["artist"],
        "track": info["title"],
        "timestamp": str(timestamp),
        "api_key": os.environ["LASTFM_API_KEY"],
        "sk": os.environ["LASTFM_SESSION"],
    }
    text = "".join(k + fields[k] for k in sorted(fields)) + os.environ["LASTFM_SECRET"]
    fields["api_sig"] = hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()
    fields["format"] = "json"
    return request("https://ws.audioscrobbler.com/2.0/", urllib.parse.urlencode(fields).encode())


def notify(info):
    services = set(os.getenv("LINXAMP_SCROBBLE", "").split(",")) & {"lastfm", "listenbrainz"}
    if not services or not info.get("artist") or not info.get("title"):
        return
    from threading import Thread

    timestamp = int(time.time() - min(240, max(0, info.get("length", 0) / 2)))

    def submit():
        for service in services:
            try:
                result = scrobble(service, info, timestamp)
                if "error" in result:
                    raise ValueError
            except (ValueError, KeyError, OSError):
                print(f"{service}: submission failed", file=sys.stderr)

    Thread(target=submit, daemon=True).start()


def component(value):
    safe = re.sub(r"[/\\\x00-\x1f]", "_", value or "").strip(". ")[:80]
    return safe or "_"


def organize(path, info, root):
    folder = root / component(info.get("artist")) / component(info.get("album"))
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("Destination outside library")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / path.name
    with path.open("rb") as src, target.open("xb") as dest:
        try:
            shutil.copyfileobj(src, dest)
            dest.flush()
        except OSError:
            target.unlink()
            raise
    return str(target)


def run(args):
    from media import metadata

    parser = argparse.ArgumentParser(prog="linxamp --library-tools")
    parser.add_argument(
        "action", choices=("analyze", "duplicates", "identify", "cover", "organize", "dj")
    )
    parser.add_argument("files", nargs="+")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--genre")
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--prefer-rated", action="store_true")
    opts = parser.parse_args(args)
    if opts.action in ("cover", "organize", "dj") and not opts.output:
        parser.error("--output required")
    if opts.action == "cover":
        from uuid import UUID

        mbid = UUID(opts.files[0])
        payload = request(f"https://coverartarchive.org/release/{mbid}/front-500", image=True)
        with opts.output.open("xb") as stream:
            stream.write(payload)
        return
    ratings = {}
    if opts.prefer_rated:
        from state import StateStore, config_path

        ratings = StateStore(config_path()).load()["ratings"]
    groups = defaultdict(list)
    candidates = []
    for src in dict.fromkeys(opts.files):
        path = Path(src).resolve(strict=True)
        if not path.is_file() or any(c in str(path) for c in "\r\n"):
            raise ValueError("Invalid audio path")
        info = metadata(str(path))
        if opts.action == "duplicates":
            signature = fingerprint(path)
            if info["length"] >= 10 and len(signature) > 20:
                groups[signature].append(str(path))
            continue
        if opts.action == "organize":
            print(organize(path, info, opts.output))
            continue
        if opts.action == "identify":
            print(
                json.dumps(
                    {"path": str(path), "matches": identify(path, info["length"])},
                    ensure_ascii=False,
                )
            )
            time.sleep(0.5)
            continue
        if opts.genre and opts.genre.casefold() not in info.get("genre", "").casefold():
            continue
        bpm, key = features(path)
        if opts.action == "dj":
            if opts.bpm and not bpm:
                continue
            candidates.append(
                (
                    abs((bpm or 0) - (opts.bpm or 120)) - ratings.get(str(path), 0) * 3,
                    info["artist"],
                    str(path),
                )
            )
        else:
            print(json.dumps({"path": str(path), "bpm": bpm, "key": key}, ensure_ascii=False))
    if opts.action == "duplicates":
        print(json.dumps([v for v in groups.values() if len(v) > 1], ensure_ascii=False))
    if opts.action == "dj":
        previous = None
        candidates.sort()
        with opts.output.open("x", encoding="utf-8") as file:
            file.write("#EXTM3U\n")
            for _ in range(min(len(candidates), opts.limit)):
                i = next((i for i, item in enumerate(candidates) if item[1] != previous), 0)
                _, previous, path = candidates.pop(i)
                file.write(path + "\n")
