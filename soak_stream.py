"""Loopback-only radio fixtures for soak.py, fed by the bundled test track."""

import subprocess
import threading
import time
from contextlib import contextmanager, nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def icy_audio(demo):
    # Omit ID3 and the duration header so each connection behaves like live radio.
    return subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            demo,
            "-t",
            "5",
            "-map_metadata",
            "-1",
            "-c:a",
            "copy",
            "-id3v2_version",
            "0",
            "-write_xing",
            "0",
            "-f",
            "mp3",
            "pipe:1",
        ],
        timeout=15,
    )


@contextmanager
def rolling_playlist(directory, demo):
    # Limit storage to a sliding window even on overnight runs.
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-re",
        "-stream_loop",
        "-1",
        "-i",
        demo,
        "-vn",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-f",
        "hls",
        "-hls_time",
        "1",
        "-hls_list_size",
        "8",
        "-hls_delete_threshold",
        "8",
        "-hls_flags",
        "delete_segments+temp_file",
        "-hls_segment_type",
        "fmp4",
        "live.m3u8",
    ]
    with subprocess.Popen(args, cwd=directory) as process:
        try:
            end = time.monotonic() + 20
            manifest = directory / "live.m3u8"
            while not manifest.exists() or manifest.read_bytes().count(b"#EXTINF") < 6:
                if process.poll() is not None or time.monotonic() >= end:
                    raise RuntimeError("FFmpeg could not start the HLS test stream")
                time.sleep(0.1)
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()


class Station(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        try:
            if self.server.audio:
                self.icy()
            else:
                self.hls()
        except ConnectionError:
            # Stopping the player closes the connection.
            pass

    def unavailable(self):
        self.server.stats["http_503"] += 1
        self.send_response(503)
        self.send_header("Retry-After", "2")
        self.end_headers()

    def hls(self):
        name = self.path.removeprefix("/")
        if name == "live.m3u8":
            # Make the manifest unavailable for four seconds every minute.
            if 44 <= (time.monotonic() - self.server.start) % 60 < 48:
                self.unavailable()
                return
            content_type = "application/vnd.apple.mpegurl"
        elif name == "init.mp4" or (
            name.startswith("live") and name.endswith(".m4s") and name[4:-4].isdigit()
        ):
            content_type = "audio/mp4"
        else:
            self.send_error(404)
            return
        try:
            data = (self.server.directory / name).read_bytes()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.server.stats["responses"] += 1

    def icy(self):
        if self.path != "/listen" or self.headers.get("Icy-MetaData") != "1":
            self.send_error(400)
            return
        stats = self.server.stats
        if stats["responses"] > stats["http_503"]:
            self.unavailable()
            return
        interval = 8192
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Icy-Name", "LinuxWinamp test")
        self.send_header("Icy-MetaInt", str(interval))
        self.end_headers()
        stats["responses"] += 1
        audio = self.server.audio
        rate = len(audio) / 5
        start = time.monotonic()
        for i in range(round(45 * rate / interval)):
            offset = i * interval % len(audio)
            block = audio[offset : offset + interval]
            if len(block) < interval:
                block += audio[: interval - len(block)]
            number = i // 16
            separator = (" - ", " – ", " — ")[number % 3]
            title = "" if number in (3, 7) else f"Test{separator}Piesă {number}"
            tag = f"StreamTitle='{title}';".encode()
            size = (len(tag) + 15) // 16
            self.wfile.write(block + bytes([size]) + tag.ljust(size * 16, b"\0"))
            delay = start + (i + 1) * interval / rate - time.monotonic()
            if self.server.stopping.wait(max(0, delay)):
                return
        stats["disconnects"] += 1


@contextmanager
def stream(directory, demo, hls, stats):
    directory.mkdir()
    source = rolling_playlist(directory, demo) if hls else nullcontext()
    with source, ThreadingHTTPServer(("127.0.0.1", 0), Station) as server:
        server.audio = None if hls else icy_audio(demo)
        server.directory = directory
        server.stopping = threading.Event()
        server.start = time.monotonic()
        server.stats = stats
        stats.update(responses=0, disconnects=0, http_503=0)
        path = "live.m3u8" if hls else "listen"
        thread = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/{path}"
        finally:
            server.stopping.set()
            server.shutdown()
            thread.join()
