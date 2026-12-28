"""One HTTP playback session, including any reconnects to an ICY station."""

import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime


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
            if name.startswith("icy-") or name in ("content-length", "retry-after"):
                try:
                    fields[name] = clean(response.get_value(key))
                except TypeError:  # Multiple values may be a GstValueArray.
                    fields[name] = ""
        self.server_delay = retry_after(fields.get("retry-after"))
        if not 200 <= self.http_status < 300:
            return False
        self.live = "content-length" not in fields and any(k.startswith("icy-") for k in fields)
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
        for key in ("organization", "genre", "title", "artist", "album"):
            ok, value = tags.get_string(key)
            if ok and (text := clean(value)):
                update["station" if key == "organization" else key] = text
        for key in ("nominal-bitrate", "bitrate"):
            ok, value = tags.get_uint(key)
            if ok and value:
                update["bitrate"] = round(value / 1000)
                break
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
                artist, sep, track = title.partition(" - ")
                if sep and artist and track:
                    info.update(title=track.strip(), artist=artist.strip())
            if station and station != title and not info.get("album"):
                info["album"] = station
        elif station:
            info["title"] = station
        return info

    def schedule(self, *, disconnected=False, network_error=False):
        if self.attempts >= len(self.delays) or self.server_delay is None:
            return False
        if self.started and not self.live:
            return False
        if disconnected:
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
            self.last_motion = now
            self.started = self.ever_started = True
            if position >= 30:
                self.attempts = 0
        old = self.status
        idle = now - self.last_motion
        self.timed_out = idle >= self.idle_timeout and (not self.started or self.live)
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
