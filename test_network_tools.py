import functools
import tempfile
import threading
import unittest
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from network_tools import Remote, capture, rewind, stations
from test_album_playback import write_track


class TestNetworkTools(unittest.TestCase):
    def server(self, handler):
        server = self.enterContext(HTTPServer(("127.0.0.1", 0), handler))
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        return server, f"http://127.0.0.1:{server.server_port}"

    def test_remote_requires_token_and_allowlist(self):
        server, url = self.server(Remote)
        server.pin = "secret"
        server.execute = Mock()
        for path, token, code in (
            ("Next", "wrong", 403),
            ("Quit", "secret", 404),
            ("Next", "secret", 204),
        ):
            request = Request(
                url + "/" + path, method="POST", headers={"Authorization": "Bearer " + token}
            )
            try:
                with urlopen(request, timeout=2) as reply:
                    self.assertEqual(reply.status, code)
            except HTTPError as error:
                error.close()
                self.assertEqual(error.code, code)
        server.execute.assert_called_once_with("Next")

    def test_local_record_and_timeshift(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        write_track(root / "tone.wav", 0, 16000 * 12, 16000)
        _, url = self.server(functools.partial(SimpleHTTPRequestHandler, directory=root))
        capture(url + "/tone.wav", 2, root / "clip.opus")
        self.assertGreater((root / "clip.opus").stat().st_size, 100)
        capture(url + "/tone.wav", 11, root / "buffer", window=10)
        rewind(root / "buffer", 4, root / "replay.opus")
        self.assertGreater((root / "replay.opus").stat().st_size, 100)
        self.assertIn("#EXTINF", (root / "buffer/live.m3u8").read_text())

    def test_station_filter(self):
        with patch(
            "network_tools.request",
            return_value=[
                {"url_resolved": "file:///tmp/x"},
                {"url_resolved": "https://example.invalid/stream"},
            ],
        ) as req:
            self.assertEqual(len(list(stations("RO", "romanian", "rock"))), 1)
            self.assertIn("countrycode=RO", req.call_args.args[0])

    def test_logo_is_opt_in_https_and_cannot_replace(self):
        from io import BytesIO

        from network_tools import station_logo

        dest = Path(self.enterContext(tempfile.TemporaryDirectory())) / "logo.png"
        with patch("network_tools.urllib.request.build_opener") as client:
            with self.assertRaises(ValueError):
                station_logo("file:///private", dest)
            client.assert_not_called()
            for payload in (b"<html>", b"\x89PNG\r\n\x1a\nabc"):
                client.return_value.open.return_value = BytesIO(payload)
                if payload.startswith(b"<"):
                    with self.assertRaises(ValueError):
                        station_logo("https://example.invalid", dest)
                else:
                    station_logo("https://example.invalid", dest)
                    self.assertEqual(dest.read_bytes(), payload)
                    client.return_value.open.return_value = BytesIO(payload)
                    with self.assertRaises(FileExistsError):
                        station_logo("https://example.invalid", dest)
