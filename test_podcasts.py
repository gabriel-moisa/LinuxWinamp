"""Loopback-only podcast fixtures and disposable podcast profiles."""

import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtTest import QTest

import podcasts as pod
from portable import identity
from test_linxamp import WindowCase, wait_for


def rss(*ids):
    items = "".join(
        f"<item><guid>{i}</guid><title>Povești din țară</title><pubDate>31 Dec</pubDate>"
        f'<enclosure type="audio/mpeg" url="/{i}.mp3"/></item>'
        for i in ids
    )
    return f"<rss><channel><title>Știință</title>{items}</channel></rss>".encode()


class TestFeeds(unittest.TestCase):
    def test_rss_consecutive_duplicates_and_atom_video(self):
        title, items = pod.parse_feed(rss(1, 1, 2), "http://example.test/series/feed")
        self.assertEqual(title, "Știință")
        self.assertEqual([x["id"] for x in items], ["1", "2"])
        self.assertEqual(items[0]["url"], "http://example.test/1.mp3")
        body = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>v</id>
        <title>Clip</title><link rel="enclosure" href="clip" type="video/mp4"/>
        </entry><entry><link rel="enclosure" href="file:///tmp/other"/></entry></feed>"""
        _, rows = pod.parse_feed(body, "https://example.test/podcast/feed")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://example.test/podcast/clip")
        self.assertEqual(pod.download_name(rows[0]), "Clip.mp4")

    def test_bounded_xml_unsupported_protocols_and_malformed_settings(self):
        for body in (
            b"<broken",
            b"<html/>",
            b"<!DOCTYPE rss><rss><channel/></rss>",
            b"x" * (pod.MAX_FEED + 1),
        ):
            with self.assertRaises(ValueError):
                pod.parse_feed(body, "http://example.test/feed")
        self.assertEqual(pod.address("http://user:pass@example.test/feed"), "")
        self.assertEqual(pod.address("file:///etc/hosts"), "")
        self.assertEqual(
            pod.address("https://EXAMPLE.test:443/feed#first"), "https://example.test/feed"
        )
        self.assertEqual(
            pod.validate(
                {"feeds": {"file:": {}}, "progress": {"x": -2}, "interval": True, "downloads": [1]}
            ),
            pod.validate({}),
        )


class TestPodcastLibrary(WindowCase):
    def setUp(self):
        super().setUp()
        self.requests = []
        self.version = 1
        self.offline = False
        self.slow = False
        self.release = threading.Event()
        outer = self

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                etag = self.headers.get("If-None-Match")
                outer.requests.append((self.path, etag))
                if outer.offline:
                    self.send_error(503)
                    return
                if self.path == "/feed":
                    if etag == f'"{outer.version}"':
                        self.send_response(304)
                        self.end_headers()
                        return
                    body = rss(1, 1, 2, 3) if outer.version == 1 else rss(4, 1, 2, 3)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/rss+xml")
                    self.send_header("ETag", f'"{outer.version}"')
                else:
                    body = (self.path + " synthetic payload").encode() * 200
                    self.send_response(200)
                    self.send_header("Content-Type", "audio/mpeg")
                if self.path != "/2.mp3":
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if outer.slow and self.path != "/feed":
                    self.wfile.write(body[:16])
                    self.wfile.flush()
                    outer.release.wait(3)
                    body = body[16:]
                try:
                    self.wfile.write(body)
                except OSError:
                    pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(self.release.set)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        ).start()
        self.url = f"http://127.0.0.1:{server.server_port}/feed"
        self.manager = self.w.podcasts
        self.dialog = self.manager.show()

    def subscribe(self):
        self.assertTrue(self.manager.refresh(self.url))
        self.assertFalse(self.manager.refresh(self.url))
        wait_for(lambda: not self.manager.pending)
        self.assertEqual(self.manager.errors, {})
        return self.manager.feeds[self.url]

    def test_conditional_refresh_manual_default_latest_offline_and_remove(self):
        feed = self.subscribe()
        self.assertEqual(self.requests, [("/feed", None)])
        self.assertEqual(self.dialog.episodes.topLevelItemCount(), 3)
        self.assertEqual(self.manager.downloads, {})
        self.assertFalse((self.root / "Music" / "Podcasts").exists())
        self.subscribe()
        self.assertEqual(self.requests[-1], ("/feed", '"1"'))
        self.assertEqual(len(self.manager.feeds), 1)
        self.dialog.latest.setCurrentIndex(2)
        self.dialog.auto_download()
        wait_for(
            lambda: (
                len(self.manager.downloads) == 2
                and all(row["status"] == pod.COMPLETE for row in self.manager.downloads.values())
            )
        )
        self.assertEqual([x[0] for x in self.requests[-2:]], ["/1.mp3", "/2.mp3"])
        saved = list(self.manager.downloads.values())
        self.assertNotEqual(saved[0]["path"], saved[1]["path"])
        for row in saved:
            path = Path(row["path"])
            self.assertEqual(path.parent, self.root / "Music" / "Podcasts")
            self.assertTrue(path.read_bytes().startswith(b"/" + row["id"].encode() + b".mp3"))
        self.assertEqual(saved[1]["length"], 0)
        self.version = 2
        self.subscribe()
        wait_for(lambda: not self.manager.active)
        self.assertEqual([x[0] for x in self.requests[-2:]], ["/feed", "/4.mp3"])
        self.assertEqual(len(self.manager.downloads), 3)
        self.manager.forget([pod.key(self.url, saved[0])])
        self.manager.queue_latest(self.url)
        self.assertEqual(len(self.manager.downloads), 2)
        self.assertTrue(Path(saved[0]["path"]).exists())
        with patch("podcast_dialog.QInputDialog.getText", return_value=("Redenumit", True)):
            self.dialog.rename.click()
        self.assertEqual(feed["alias"], "Redenumit")
        self.offline = True
        self.manager.data["launch"] = True
        self.manager.set_interval(60)
        manager = self.reopen().podcasts
        wait_for(lambda: bool(manager.errors))
        self.assertEqual(manager.feeds[self.url]["alias"], "Redenumit")
        self.assertEqual(len(manager.feeds[self.url]["episodes"]), 4)
        self.assertTrue(manager.timer.isActive())
        manager.remove(self.url)
        self.assertEqual(len(manager.downloads), 2)
        self.assertTrue(Path(saved[1]["path"]).exists())

    def test_cancel_selected_retry_one_and_shutdown_mid_stream(self):
        feed = self.subscribe()
        self.slow = True
        for i in range(3):
            self.dialog.episodes.topLevelItem(i).setSelected(True)
        self.dialog.download.click()
        records = list(self.manager.downloads.values())
        wait_for(lambda: records[0]["done"] > 0)
        self.dialog.history.selectAll()
        self.dialog.cancel.click()
        wait_for(lambda: not self.manager.active)
        self.assertEqual([r["status"] for r in records], [pod.CANCELLED] * 3)
        folder = self.root / "Music" / "Podcasts"
        self.assertEqual(list(folder.iterdir()), [])
        self.slow = False
        self.manager.retry([pod.key(self.url, feed["episodes"][1])])
        wait_for(lambda: records[1]["status"] == pod.COMPLETE)
        self.assertEqual(len(list(folder.iterdir())), 1)
        self.slow = True
        self.manager.retry([pod.key(self.url, feed["episodes"][2])])
        wait_for(lambda: records[2]["done"] > 0)
        new = self.reopen().podcasts
        self.assertEqual(
            [r["status"] for r in new.downloads.values()],
            [pod.CANCELLED, pod.COMPLETE, pod.INTERRUPTED],
        )
        self.assertEqual(len(list(folder.iterdir())), 1)

    def test_replaced_download_volume_fails_safely_then_retries_on_return(self):
        feed = self.subscribe()
        folder = self.root / "device"
        folder.mkdir()
        self.manager.data.update(folder=str(folder), identity=list(identity(folder)))
        folder.rename(self.root / "away")
        folder.mkdir()
        self.manager.queue(self.url, feed["episodes"][:1])
        row = next(iter(self.manager.downloads.values()))
        self.assertEqual(row["status"], pod.FAILED)
        self.assertEqual(list(folder.iterdir()), [])
        folder.rmdir()
        (self.root / "away").rename(folder)
        self.manager.retry(list(self.manager.downloads))
        wait_for(lambda: row["status"] == pod.COMPLETE)
        self.assertEqual(Path(row["path"]).parent, folder)

    def test_failed_response_and_missing_download_do_not_play_a_stream(self):
        item = self.subscribe()["episodes"][0]
        self.offline = True
        self.manager.queue(self.url, [item])
        row = self.manager.downloads[pod.key(self.url, item)]
        wait_for(lambda: row["status"] == pod.FAILED)
        self.assertFalse(list((self.root / "Music" / "Podcasts").iterdir()))
        self.offline = False
        self.manager.retry(list(self.manager.downloads))
        wait_for(lambda: row["status"] == pod.COMPLETE)
        Path(row["path"]).rename(self.root / "moved.mp3")
        self.dialog.tabs.setCurrentIndex(1)
        self.dialog.history.selectAll()
        with patch.object(self.w, "play_rows") as play:
            self.dialog.play_file.click()
            play.assert_not_called()
        self.assertEqual(row["status"], pod.FAILED)
        self.assertTrue(self.dialog.retry.isEnabled())
        self.assertTrue((self.root / "moved.mp3").is_file())

    def test_queue_order_metadata_and_resume_after_restart(self):
        feed = self.subscribe()
        self.w.queue.clear()
        for i in (2, 0):
            self.dialog.episodes.topLevelItem(i).setSelected(True)
        self.dialog.enqueue.click()
        self.assertEqual(self.w.queue, [feed["episodes"][i]["url"] for i in (0, 2)])
        self.assertEqual(self.w.entry_override(0, queue=True), "Știință — Povești din țară")
        self.w.engine.progress.emit(35, 180)
        key = pod.key(self.url, feed["episodes"][0])
        self.assertEqual(self.manager.data["progress"][key], 35)
        w = self.reopen()
        with patch.object(w.engine, "seek") as seek:
            w.engine.progress.emit(0, 180)
            w.engine.progress.emit(0, 180)
            seek.assert_called_once_with(35)
            w.track_changed()
            w.engine.progress.emit(0, 40)
            self.assertNotIn(key, w.podcasts.data["progress"])
            w.engine.progress.emit(35, 180)
            with patch.object(w, "finish"):
                w.engine.finished.emit()
            self.assertNotIn(key, w.podcasts.data["progress"])
            w.track_changed()
            w.engine.progress.emit(0, 180)
            seek.assert_called_once_with(35)

    def test_downloaded_audio_uses_real_local_playback_and_seeks(self):
        feed = self.subscribe()
        item = feed["episodes"][0]
        path = self.root / "fixture.wav"
        with wave.open(str(path), "wb") as stream:
            stream.setparams((1, 2, 8000, 0, "NONE", ""))
            stream.writeframes(bytes(8000 * 2 * 90))
        key = pod.key(self.url, item)
        self.manager.downloads[key] = {
            **item,
            "feed": self.url,
            "show": "Știință",
            "status": pod.COMPLETE,
            "path": str(path),
            "done": path.stat().st_size,
        }
        self.manager.index_sources()
        self.manager.data["progress"][key] = 30
        self.manager.play([(self.url, item)])
        self.assertEqual(self.w.src, str(path))
        wait_for(lambda: self.w.engine.position > 30)
        self.w.engine.stop()
        self.assertIn(key, self.manager.data["progress"])
        QTest.qWait(20)
