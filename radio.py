"""One HTTP playback session, including any reconnects to an ICY station."""

import re
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

TRACK_SEPARATOR = re.compile(" [-–—] ")


def clean(text):
    return " ".join(text.split())[:1024] if isinstance(text, str) else ""


def retry_after(value):
    """Honor both seconds and HTTP dates. An invalid hint disables automatic retry."""
    if not value:
        return 0
    try:
        if value.isascii() and value.isdigit():
            return int(value)
        when = parsedate_to_datetime(value)
        return max(0, (when - datetime.now(UTC)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


class StreamSession:
    delays = (1, 2, 4)
    idle_timeout = 12

    def __init__(self, src):
        self.src = src
        self.attempts = 0
        self.ever_started = False
        self.live = False
        self.tags = {}
        self.begin()

    def begin(self):
        # A new response may have different track tags even at the same URL.
        self.tags.clear()
        self.icy = False
        self.title_codec = None
        self.manifest = False
        self.hls_live = False
        self.played = 0.0
        self.http_status = 0
        self.server_delay = 0
        self.retry_at = None
        self.resume()
        self.started = False
        self.percent = 0
        self.peak_percent = 0
        self.status = ("Connecting", "")

    def resume(self):
        self.last_motion = time.monotonic()
        self.timed_out = False

    def buffering(self, percent):
        self.percent = percent
        # A server repeatedly filling and draining the same small buffer
        # must still hit the startup deadline.
        if not self.started and percent > self.peak_percent:
            self.peak_percent = percent
            self.resume()

    def headers(self, structure):
        self.http_status = structure.get_value("http-status-code") or 0
        response = structure.get_value("response-headers")
        if not response:
            return False
        fields = {}
        for i in range(response.n_fields()):
            key = response.nth_field_name(i)
            name = key.lower()
            if name.startswith("icy-") or name in ("content-length", "content-type", "retry-after"):
                try:
                    fields[name] = clean(response.get_value(key))
                except TypeError:  # Multiple values may be a GstValueArray.
                    fields[name] = ""
        self.server_delay = retry_after(fields.get("retry-after"))
        if not 200 <= self.http_status < 300:
            return False
        # A redirect or a URL without an extension can be handled by the
        # older HLS plugin in an ordinary playbin. Later headers are segments.
        content_type = fields.get("content-type", "").partition(";")[0].strip().lower()
        if content_type in (
            "application/vnd.apple.mpegurl",
            "application/x-mpegurl",
            "audio/mpegurl",
            "audio/x-mpegurl",
        ):
            self.manifest = True
        self.live = "content-length" not in fields and any(k.startswith("icy-") for k in fields)
        interval = fields.get("icy-metaint", "")
        self.icy = self.live and interval.isdigit() and bool(interval.strip("0"))
        update = {}
        for source, field in (("icy-name", "station"), ("icy-genre", "genre")):
            if fields.get(source):
                update[field] = fields[source]
        bitrate = fields.get("icy-br", "")
        if bitrate.isascii() and bitrate.isdigit() and len(bitrate) <= 6:
            update["bitrate"] = int(bitrate)
        return self.update(update)

    def read_tags(self, tags):
        update = {}
        title_present = False
        for key in ("organization", "genre", "title", "artist", "album"):
            ok, value = tags.get_string(key)
            if key == "title":
                title_present = ok
            if ok and (text := clean(value)):
                update["station" if key == "organization" else key] = text
        for key in ("nominal-bitrate", "bitrate"):
            ok, value = tags.get_uint(key)
            if ok and value:
                update["bitrate"] = round(value / 1000)
                break
        previous = self.tags.get("title")
        title = update.get("title")
        clear = False
        if self.icy:
            # icydemux drops an empty StreamTitle. A decoder which used to
            # include it now sends a complete codec tag list without it.
            # A separate bitrate or station-only message is not a reset.
            _, codec = tags.get_string("audio-codec")
            if title:
                if codec or previous != title:
                    self.title_codec = codec
            elif title_present or (codec and codec == self.title_codec):
                clear = True
                self.title_codec = None
        if self.live and previous and (clear or (title and title != previous)):
            for key in ("title", "artist", "album"):
                self.tags.pop(key, None)
            self.tags.update(update)
            return True
        return self.update(update)

    def update(self, tags):
        if all(self.tags.get(k) == v for k, v in tags.items()):
            return False
        self.tags.update(tags)
        return True

    def display(self, fallback):
        info = {**fallback, **self.tags}
        title = self.tags.get("title", "")
        station = self.tags.get("station", "")
        if title:
            if self.live and not self.tags.get("artist"):
                parts = TRACK_SEPARATOR.split(title, maxsplit=1)
                if len(parts) == 2 and all(parts):
                    info.update(artist=parts[0], title=parts[1])
            if station and station != title and not info.get("album"):
                info["album"] = station
        elif station:
            info["title"] = station
        return info

    def schedule(self, *, disconnected=False, network_error=False):
        if self.attempts >= len(self.delays) or self.server_delay is None:
            return False
        if self.started and not (self.live or self.hls_live):
            return False
        if disconnected:
            # A live HLS playlist can become finite with EXT-X-ENDLIST.
            # Only ICY should reconnect on an ordinary end of stream.
            if not self.live:
                return False
        elif self.http_status not in (408, 500, 502, 503, 504) and (
            self.http_status >= 400 or not network_error
        ):
            return False
        delay = max(self.delays[self.attempts], self.server_delay)
        if delay > 60:
            return False
        self.attempts += 1
        self.retry_at = time.monotonic() + delay
        self.status = ("Reconnecting", f"{self.attempts}/{len(self.delays)}")
        return True

    def progress(self, position, previous):
        now = time.monotonic()
        if position > previous:
            # A live HLS clock can start far inside a sliding window. Count
            # actual playback between polls, not its absolute timestamp.
            if self.attempts:
                self.played += min(position - previous, now - self.last_motion, 1)
                if self.played >= 30:
                    self.attempts = 0
            self.last_motion = now
            self.started = self.ever_started = True
        old = self.status
        idle = now - self.last_motion
        self.timed_out = idle >= self.idle_timeout and (
            not self.started or self.live or self.hls_live
        )
        if idle > 1:
            self.status = ("Buffering", f"{self.percent}%" if 0 < self.percent < 100 else "")
        elif self.started:
            self.status = None
        return old != self.status


def configure_http(_playbin, source):
    # Handle retries in one place. In particular, avoid rapid consecutive
    # requests from souphttpsrc on a 503 before the user can press Stop.
    if source.find_property("retries"):
        source.set_property("retries", 0)


def configure_hls(_playbin, element, settings):
    # Playlist and fragment requests use the adaptive demuxer's own client.
    # GStreamer 1.24 has no backoff properties. Newer releases default to
    # zero delay and can otherwise hammer a failing station between UI polls.
    if not element.find_property("retry-backoff-factor"):
        return
    element.set_property("retry-backoff-factor", 1.0)
    if element.find_property("max-retries"):
        element.set_property("max-retries", 3 if settings["reconnect"] else 0)
