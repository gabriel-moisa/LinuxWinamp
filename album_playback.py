"""Bounded local playlist lookahead for playbin's gapless URI handoff."""

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from weakref import ref

from playlists import ext, web

# Keep the original sample grid through the mixer. Resetting a resampler
# between files can round away one frame on each side of a CD track split.
RATES = (44100, 48000, 88200, 96000, 176400, 192000)


@dataclass(frozen=True)
class Track:
    index: int
    src: str
    uri: str
    duration: float
    gains: dict


def sequential(player):
    s = player.s
    return s.get("gapless", False) and not s["fade"] and not s["shuffle"] and s["repeat"] != "Track"


def eligible(src):
    # Use local audio containers only. Encoder delay metadata varies by codec.
    return not web(src) and ext(src) in ("flac", "wav", "mp3", "ogg", "opus", "aac", "m4a")


class Album:
    """Prepare on Qt's thread, select a URI on the streaming thread.

    playbin can request another file before even the first STREAM_START.
    Keep successors ready and commit each on its own audio pad event,
    never on a URI notification (which may be several seconds early).
    """

    @classmethod
    def prepare(cls, player):
        if not sequential(player) or not eligible(player.src):
            return None
        info = player.info()
        if info.get("rate") not in RATES or not info["length"]:
            return None
        album = cls(player, info)
        album.refill()
        return album if album.prepared else None

    def __init__(self, player, info):
        self.player = ref(player)
        self.rate = int(info["rate"])
        self.duration = info["length"]
        self.next_index = player.index + 1
        self.lengths = {}
        self.prepared = deque()
        self.armed = deque()
        self.boundaries = deque()
        self.started = False
        self.cancelled = False

    def refill(self):
        player = self.player()
        # Small clips can fit entirely inside playbin's decode queues. Keep
        # at least two successors, extending to two seconds (eight rows max)
        # without touching the rest of a potentially very large playlist.
        self.lengths = {i: t for i, t in self.lengths.items() if i > player.index}
        while (
            self.next_index < len(player.queue)
            and len(self.lengths) < 8
            and (len(self.lengths) < 2 or sum(self.lengths.values()) < 2)
        ):
            i = self.next_index
            src = player.queue[i]
            if not eligible(src) or player.requests.interrupts(i - 1) or not Path(src).is_file():
                break
            info = player.info(src)
            if info.get("rate") != self.rate or not info["length"]:
                break
            self.prepared.append(
                Track(
                    i,
                    src,
                    Path(src).absolute().as_uri(),
                    info["length"],
                    dict(info.get("replaygain") or {}),
                )
            )
            self.lengths[i] = info["length"]
            self.next_index += 1

    def valid(self, track, *, at_boundary=False):
        # Also recheck at the boundary. The playlist or playback policy may
        # have changed after playbin already started decoding the queued URI.
        # Only read plain Python state here. No UI, metadata or filesystem I/O.
        player = self.player()
        if player is None or self.cancelled or not sequential(player):
            return False
        s = player.s
        engine = player.engine
        return (
            (not at_boundary or player.index + 1 == track.index)
            and not engine.stop_after
            and engine.fade_out_at is None
            and not player.requests.interrupts(track.index - 1)
            and player.queue[track.index : track.index + 1] == [track.src]
            and (not s["eq_auto"] or s["track_eq"].get(track.src, s["eq"]) == s["eq"])
        )

    def queue_next(self, pipe):
        if self.prepared:
            track = self.prepared.popleft()
            if self.valid(track):
                self.armed.append(track)
                pipe.props.uri = track.uri

    def boundary(self):
        track = self.armed.popleft() if self.armed else None
        if not track or not self.valid(track, at_boundary=True):
            self.cancelled = True
            track = None
        self.boundaries.append(track)
        return track
