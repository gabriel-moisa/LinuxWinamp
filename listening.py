"""Accumulate confirmed playback across interruptions in one track start."""

from time import time

from playlists import web


def remembers(settings, src):
    return settings["remember_streams" if web(src) else "remember_files"]


def expire_history(settings, now=None):
    """Keep recent sources separate from ratings and qualified play counts."""
    now = int(time() if now is None else now)
    days = settings["history_days"]
    dates = settings["history_dates"]
    history = settings["history"]
    if not days and not dates:
        # Keep undated legacy history intact until retention is enabled.
        return False
    active = {}
    for src in history:
        stamp = dates.get(src)
        if type(stamp) is not int or not 0 < stamp <= now:
            # Old profiles lack dates for short plays. Removing them based on
            # last_played would treat some recent listens as years old.
            stamp = now
        if not days or stamp >= now - days * 86400:
            active[src] = stamp
    settings["history_dates"] = active
    if len(active) == len(history):
        return False
    history[:] = active
    return True


class Listening:
    """Each deck gets one clock. A reconnect reuses its clock."""

    def __init__(self, src, settings):
        self.src = src
        self.settings = settings
        self.finished = not remembers(settings, src)
        self.elapsed = 0.0
        self.duration = 0.0
        self.restart()

    def restart(self, now=None, position=0.0):
        # Preserve completed intervals across a pause, seek or reconnect.
        self.previous = position
        self.last = now
        self.wall = self.media = 0.0
        self.saved = self.elapsed

    def advance(self, now, position, duration):
        if self.finished:
            return False
        if not remembers(self.settings, self.src):
            self.finished = True
            return False
        self.duration = duration
        if self.last is None or now <= self.last or position <= self.previous:
            self.restart(now, position)
            return False
        wall = now - self.last
        motion = position - self.previous
        if motion > wall + 0.5:
            # A sliding HLS window can move the decoder clock by minutes.
            self.restart(now, position)
            return False
        self.previous, self.last = position, now
        self.wall += wall
        self.media += motion
        # Bound each continuous interval by both clocks. Accumulating each
        # separately avoids losing a little time to jitter on every UI tick.
        self.elapsed = self.saved + min(self.wall, self.media)
        threshold = self.settings["count_seconds"]
        percent = self.settings["count_percent"]
        if duration > 0 and percent:
            threshold = min(threshold, duration * percent / 100)
        self.finished = self.elapsed >= threshold
        return self.finished
