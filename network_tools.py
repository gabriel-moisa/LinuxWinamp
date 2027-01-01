"""Network actions run in a separate, explicitly launched process."""

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from music_tools import NoRedirect, request
from playlists import valid_stream

COMMANDS = ("Previous", "PlayPause", "Next", "Stop")
REMOTE_HTML = """<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
<title>LinxAmp</title><style>body{background:#121927;color:#fff;text-align:center;font:20px system-ui}
main{max-width:390px;margin:12vh auto}input,button{box-sizing:border-box;font:inherit;padding:1em;border-radius:12px;border:0}
input{width:96%;background:#293044;color:white}button{width:46%;margin:2%;background:#96e6c6}</style>
<main><h1>LinxAmp</h1><input type=password id=code placeholder="PIN" autocomplete=off>
<div id=pad></div><output id=result></output></main>
<script>for (const [command,label] of Object.entries({Previous:"⏮",PlayPause:"⏯",Next:"⏭",Stop:"⏹"})){
const b=document.createElement("button"); b.textContent=label;b.title=command;
b.onclick=async()=>{const r=await fetch("/"+command,{method:"POST",headers:{Authorization:"Bearer "+document.querySelector("#code").value}});
document.querySelector("#result").textContent=r.ok?"✓":"×"};document.querySelector("#pad").append(b)}</script>"""


class Remote(BaseHTTPRequestHandler):
    timeout = 3

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(REMOTE_HTML.encode())

    def do_POST(self):
        auth = self.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(auth, b"Bearer " + self.server.pin.encode()):
            self.send_error(403)
            return
        command = self.path[1:]
        if command not in COMMANDS:
            self.send_error(404)
            return
        try:
            self.server.execute(command)
        except RuntimeError:
            self.send_error(503)
            return
        self.send_response(204)
        self.end_headers()


def remote(port):
    import dbus

    import launcher

    def execute(command):
        try:
            bus = dbus.SessionBus()
            if not bus.name_has_owner(launcher.BUS_NAME):
                raise RuntimeError
            obj = bus.get_object(launcher.BUS_NAME, launcher.BUS_PATH, introspect=False)
            dbus.Interface(obj, "org.mpris.MediaPlayer2.Player").get_dbus_method(command)(timeout=3)
        except dbus.DBusException as error:
            raise RuntimeError from error

    with HTTPServer(("127.0.0.1", port), Remote) as server:
        server.pin = secrets.token_urlsafe(24)
        server.execute = execute
        print(f"http://127.0.0.1:{server.server_port}/  PIN {server.pin}", flush=True)
        server.serve_forever()


def stations(country, language, genre):
    params = {"limit": 200, "hidebroken": "true", "order": "clickcount", "reverse": "true"}
    for key, value in (("countrycode", country), ("language", language), ("tag", genre)):
        if value:
            params[key] = value
    rows = request(
        "https://de1.api.radio-browser.info/json/stations/search?" + urllib.parse.urlencode(params)
    )
    for row in rows:
        src = row.get("url_resolved")
        if isinstance(src, str) and valid_stream(src):
            yield {
                k: row.get(k, "") for k in ("name", "favicon", "countrycode", "language", "tags")
            } | {"url": src}


def capture(source, duration, output, at=None, window=0):
    if not valid_stream(source) or not 1 <= duration <= 86400 or not 0 <= window <= 3600:
        raise ValueError("Invalid source, duration or timeshift window")
    if at:
        delay = datetime.fromisoformat(at).timestamp() - time.time()
        if delay < 0:
            raise ValueError("Start time already passed")
        time.sleep(delay)
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-protocol_whitelist",
        "http,https,tcp,tls,crypto",
        "-rw_timeout",
        "15000000",
        "-i",
        source,
        "-vn",
        "-t",
        str(duration),
        "-c:a",
        "libopus",
        "-b:a",
        "128k",
    ]
    if window:
        if window < 10:
            raise ValueError("Use a window of at least 10 seconds")
        output.mkdir(mode=0o700)
        command += [
            "-f",
            "hls",
            "-hls_segment_type",
            "fmp4",
            "-hls_time",
            "5",
            "-hls_list_size",
            str(window // 5),
            "-hls_flags",
            "delete_segments+temp_file",
            str(output.absolute() / "live.m3u8"),
        ]
    else:
        command += ["-f", "opus", str(output.absolute())]
    subprocess.run(command, check=True, timeout=duration + 60)


def rewind(folder, seconds, output):
    """Freeze a section of the rolling buffer to a seekable local Opus file."""
    import shutil
    import tempfile
    from contextlib import ExitStack

    if not 1 <= seconds <= 3600 or not folder.is_dir():
        raise ValueError("Choose a timeshift directory and a duration between 1 and 3600")
    with ExitStack() as stack:
        index = folder / "live.m3u8"
        if index.is_symlink() or not index.is_file() or index.stat().st_size > 128 * 1024:
            raise ValueError("Missing or invalid timeshift index")
        entries = [
            line
            for line in index.read_text().splitlines()
            if re.fullmatch(r"live[0-9]{1,10}\.m4s", line)
        ]
        segments = entries[-((seconds + 4) // 5 + 1) :]
        if not segments:
            raise ValueError("Wait for the first timeshift segment")
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=output.parent)))
        source = temp / "snapshot.mp4"
        with source.open("xb") as dest:
            for name in ["init.mp4", *segments]:
                path = folder / name
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
                    raise ValueError("Invalid timeshift segment")
                with path.open("rb") as src:
                    shutil.copyfileobj(src, dest)
        target = temp / "snapshot.opus"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe",
                "-sseof",
                "-" + str(seconds),
                "-i",
                str(source),
                "-t",
                str(seconds),
                "-c:a",
                "libopus",
                str(target),
            ],
            check=True,
            timeout=300,
        )
        os.link(target, output)


def station_logo(url, output):
    if not valid_stream(url) or not url.startswith("https://"):
        raise ValueError("Choose an HTTPS logo")
    with urllib.request.build_opener(NoRedirect).open(url, timeout=12) as response:
        payload = response.read(512 * 1024 + 1)
    if len(payload) > 512 * 1024 or not payload.startswith(
        (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"\x00\x00\x01\x00")
    ):
        raise ValueError("Expected a small PNG, JPEG or ICO")
    with output.open("xb") as file:
        file.write(payload)


def library(service, server, query, track, output):
    parsed = urllib.parse.urlsplit(server)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use an HTTPS library base URL without credentials")
    if track and (not output or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", track)):
        raise ValueError("Specify a track ID and destination")
    headers = {"User-Agent": "LinxAmp"}
    if service == "jellyfin":
        headers["X-Emby-Token"] = os.environ["JELLYFIN_TOKEN"]
        endpoint = f"Audio/{track}/stream" if track else "Items"
        params = (
            {"static": "true"}
            if track
            else {
                "Recursive": "true",
                "IncludeItemTypes": "Audio",
                "SearchTerm": query,
                "Limit": 100,
            }
        )
    else:
        salt = secrets.token_hex(16)
        token = hashlib.md5(
            (os.environ["SUBSONIC_PASSWORD"] + salt).encode(), usedforsecurity=False
        ).hexdigest()
        params = {
            "u": os.environ["SUBSONIC_USER"],
            "t": token,
            "s": salt,
            "c": "LinxAmp",
            "v": "1.16.1",
            "f": "json",
        }
        endpoint = "rest/stream.view" if track else "rest/search3.view"
        params.update(
            {"id": track, "format": "raw"} if track else {"query": query, "songCount": 100}
        )
    url = server.rstrip("/") + "/" + endpoint + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as reply:
        if not track:
            data = json.loads(reply.read(4 * 1024 * 1024))
            if service == "jellyfin":
                return [{"id": x["Id"], "title": x["Name"]} for x in data["Items"]]
            return data["subsonic-response"]["searchResult3"].get("song", [])
        if reply.headers.get_content_type() in (
            "application/json",
            "text/html",
            "text/xml",
            "application/xml",
        ):
            raise ValueError("Library did not return media")
        with output.open("xb") as file:
            try:
                while block := reply.read(1024 * 1024):
                    if file.tell() + len(block) > 2**31:
                        raise ValueError("Track too large")
                    file.write(block)
                file.flush()
            except Exception:
                output.unlink()
                raise
        return str(output)


def cast(source, name, mime):
    import pychromecast

    devices, browser = pychromecast.get_listed_chromecasts(
        friendly_names=[name], discovery_timeout=8
    )
    try:
        if not devices:
            raise ValueError("Chromecast not found")
        receiver = devices[0]
        receiver.wait(timeout=10)
        receiver.media_controller.play_media(source, mime)
        receiver.media_controller.block_until_active(timeout=15)
        receiver.disconnect()
    finally:
        pychromecast.discovery.stop_discovery(browser)


def dlna(source, description):
    import upnpclient

    transport = upnpclient.Device(description).AVTransport
    transport.SetAVTransportURI(InstanceID=0, CurrentURI=source, CurrentURIMetaData="")
    transport.Play(InstanceID=0, Speed="1")


def run(args):
    p = argparse.ArgumentParser(prog="linxamp --network")
    p.add_argument(
        "action",
        choices=(
            "remote",
            "stations",
            "record",
            "timeshift",
            "rewind",
            "logo",
            "jellyfin",
            "subsonic",
            "navidrome",
            "cast",
            "dlna",
        ),
    )
    p.add_argument("--port", type=int, default=8790)
    p.add_argument("--country")
    p.add_argument("--language")
    p.add_argument("--genre")
    p.add_argument("--source", default="")
    p.add_argument("--output", type=Path)
    p.add_argument("--seconds", type=int, default=3600)
    p.add_argument("--window", type=int, default=600)
    p.add_argument("--at")
    p.add_argument("--authorized", action="store_true")
    p.add_argument("--search", default="")
    p.add_argument("--track")
    p.add_argument("--device")
    p.add_argument("--mime", default="audio/mpeg")
    o = p.parse_args(args)
    if o.action in ("rewind", "logo"):
        if not o.output or not o.source:
            p.error("Specify --source and --output")
        if o.action == "logo":
            return station_logo(o.source, o.output)
        return rewind(Path(o.source), o.seconds, o.output)
    if o.action == "remote":
        return remote(o.port)
    if o.action == "stations":
        rows = list(stations(o.country, o.language, o.genre))
        if o.output:
            with o.output.open("x", encoding="utf-8") as file:
                file.write("#EXTM3U\n")
                for row in rows:
                    title = " ".join(row["name"].splitlines())
                    file.write(f"#EXTINF:-1,{title}\n{row['url']}\n")
        print(json.dumps(rows, ensure_ascii=False))
        return
    if o.action in ("record", "timeshift"):
        if not o.authorized or not o.output:
            p.error("Use --authorized only for streams you may record. Specify --output.")
        capture(o.source, o.seconds, o.output, o.at, o.window if o.action == "timeshift" else 0)
    elif o.action in ("cast", "dlna"):
        if not valid_stream(o.source) or not o.device:
            p.error("Specify authorized --source and --device")
        if o.action == "cast":
            cast(o.source, o.device, o.mime)
        elif valid_stream(o.device):
            dlna(o.source, o.device)
        else:
            p.error("Use a renderer description URL")
    else:
        print(
            json.dumps(library(o.action, o.source, o.search, o.track, o.output), ensure_ascii=False)
        )
