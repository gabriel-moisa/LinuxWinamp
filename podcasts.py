"""Bounded RSS feeds and the durable parts of podcast subscriptions and downloads."""

from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from PyQt6.QtCore import QUrl

from playlists import valid_stream
from portable import filename, valid_identity

MAX_FEED = 4 * 1024 * 1024
LATEST = (0, 1, 2, 3, 5)
INTERVALS = (0, 60, 360, 1440)
QUEUED = "Queued"
ACTIVE = "Downloading"
COMPLETE = "Downloaded"
FAILED = "Download failed"
CANCELLED = "Cancelled"
INTERRUPTED = "Interrupted"
MEDIA = {
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/ogg": ".ogg",
    "audio/aac": ".aac",
    "audio/flac": ".flac",
    "audio/x-wav": ".wav",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}
SUFFIXES = frozenset(
    [
        ".mp3",
        ".mp4",
        ".m4a",
        ".m4b",
        ".m4v",
        ".mpg",
        ".mpeg",
        ".mov",
        ".wav",
        ".webm",
        ".ogg",
        ".ogv",
        ".opus",
        ".oga",
        ".flac",
        ".aac",
        ".mkv",
        ".avi",
        ".wmv",
        ".wma",
    ]
)


def address(value):
    """Use only web URLs. A feed must never send a local file into the queue."""
    if not isinstance(value, str) or not 0 < len(value) <= 8192 or not valid_stream(value):
        return ""
    url = QUrl(value)
    if url.userInfo():
        return ""
    url.setFragment(None)
    if url.port() == (443 if url.scheme() == "https" else 80):
        url.setPort(-1)
    if not url.path():
        url.setPath("/")
    return bytes(url.toEncoded()).decode("ascii")


def _text(value, limit=1024):
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def _integer(value):
    return value if type(value) is int and 0 <= value < 2**63 else 0


def _path(value):
    return value if isinstance(value, str) and value.startswith("/") and "\0" not in value else ""


def _episode(row):
    if not isinstance(row, dict):
        return None
    url = address(row.get("url"))
    if not url:
        return None
    return {
        "id": _text(row.get("id"), 8192) or url,
        "title": _text(row.get("title")) or url,
        "url": url,
        "date": _text(row.get("date"), 128),
        "type": _text(row.get("type"), 96),
        "length": _integer(row.get("length")),
    }


def _rows(value):
    return value if isinstance(value, list) else []


def _items(value):
    return value.items() if isinstance(value, dict) else ()


def key(feed, episode):
    return feed + "\n" + episode["id"]


def validate(value):
    """Validate persisted settings without touching a mount or starting network activity."""
    data = value if isinstance(value, dict) else {}
    feeds = {}
    downloads = {}
    for url, saved in _items(data.get("feeds")):
        url = address(url)
        if not url or not isinstance(saved, dict):
            continue
        episodes = {}
        for raw in _rows(saved.get("episodes")):
            item = _episode(raw)
            if item:
                episodes.setdefault(item["id"], item)
        latest = _integer(saved.get("latest"))
        feeds[url] = {
            "title": _text(saved.get("title")) or url,
            "alias": _text(saved.get("alias")),
            "episodes": list(episodes.values()),
            "etag": _text(saved.get("etag")),
            "modified": _text(saved.get("modified")),
            "latest": latest if latest in LATEST else 0,
            "seen": list(
                dict.fromkeys(_text(k, 8192) for k in _rows(saved.get("seen")) if _text(k))
            ),
        }
    for _, saved in _items(data.get("downloads")):
        item = _episode(saved)
        feed = address(saved.get("feed")) if item else ""
        if not feed:
            continue
        status = saved.get("status")
        if status not in (COMPLETE, FAILED, CANCELLED, INTERRUPTED):
            status = INTERRUPTED
        path = _path(saved.get("path"))
        if status == COMPLETE and not path:
            status = FAILED
        downloads[key(feed, item)] = {
            **item,
            "feed": feed,
            "show": _text(saved.get("show")) or feed,
            "status": status,
            "path": path,
            "done": _integer(saved.get("done")),
        }
    progress = {
        k: seconds
        for k, seconds in _items(data.get("progress"))
        if isinstance(k, str) and "\n" in k and _integer(seconds)
    }
    interval = _integer(data.get("interval"))
    folder = _path(data.get("folder"))
    identity = data.get("identity")
    return {
        "feeds": feeds,
        "downloads": downloads,
        "progress": progress,
        "launch": data.get("launch") is True,
        "interval": interval if interval in INTERVALS else 0,
        "folder": folder,
        "identity": list(identity) if folder and valid_identity(identity) else [],
    }


class _FeedBuilder(ET.TreeBuilder):
    def doctype(self, *args):
        raise ValueError("Invalid podcast feed")


def _tag(node):
    return node.tag.rsplit("}", 1)[-1].lower()


def _field(parent, *names):
    for child in parent:
        if _tag(child) in names:
            return _text("".join(child.itertext()))
    return ""


def _enclosure(item, base):
    for child in item:
        tag = _tag(child)
        if tag != "enclosure" and not (tag == "link" and child.get("rel") == "enclosure"):
            continue
        raw = child.get("url") or child.get("href")
        if not raw:
            continue
        try:
            url = address(urljoin(base, raw.strip()))
        except ValueError:
            continue
        kind = child.get("type", "").lower().split(";", 1)[0].strip()
        if not url or (
            kind
            and kind != "application/octet-stream"
            and not kind.startswith(("audio/", "video/"))
        ):
            continue
        length = child.get("length", "")
        return _episode(
            {
                "url": url,
                "type": kind,
                "length": int(length) if length.isdecimal() and len(length) <= 18 else 0,
                "id": _field(item, "guid", "id") or url,
                "title": _field(item, "title") or url,
                "date": _field(item, "pubdate", "published", "updated"),
            }
        )


def parse_feed(body, base):
    """Read RSS 2.0 and Atom enclosures in publisher order, once per GUID."""
    if len(body) > MAX_FEED:
        raise ValueError("Feed too large")
    try:
        root = ET.fromstring(body, parser=ET.XMLParser(target=_FeedBuilder()))
    except (ET.ParseError, LookupError, UnicodeError) as exc:
        raise ValueError("Invalid podcast feed") from exc
    if _tag(root) == "rss":
        root = next((child for child in root if _tag(child) == "channel"), None)
    if root is None or _tag(root) not in ("channel", "feed"):
        raise ValueError("Invalid podcast feed")
    episodes = {}
    for item in root:
        if _tag(item) in ("item", "entry"):
            episode = _enclosure(item, base)
            if episode:
                episodes.setdefault(episode["id"], episode)
    return _field(root, "title") or base, list(episodes.values())


def download_name(item):
    path = unquote(urlsplit(item["url"]).path)
    suffix = Path(path).suffix.lower()
    if suffix not in SUFFIXES:
        suffix = MEDIA.get(item["type"], ".media")
    title = filename(item["title"])
    if title.lower().endswith(suffix):
        title = title[: -len(suffix)]
    return (title or "Podcast") + suffix


def resume_at(saved, duration):
    """Never seek to a stale bookmark beyond a shorter replacement or into the credits."""
    return saved if duration >= 60 and 5 <= saved < duration - 10 else 0
