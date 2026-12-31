"""Extra indexed Library fields and safe, display-only track title patterns."""

import os
from functools import lru_cache

from listening import expire_history
from playlists import web

MAX_PATTERN = 512
MAX_QUERY = 1024
TITLE_FIELDS = (
    "artist",
    "title",
    "album",
    "albumartist",
    "tracknumber",
    "discnumber",
    "date",
    "genre",
    "composer",
    "codec",
    "filename",
)
EXAMPLE = "[%artist% - ][%tracknumber%. ]%title%[ (%album%)]"


class PatternError(ValueError):
    def __init__(self, offset):
        self.position = offset + 1
        super().__init__(self.position)


@lru_cache(maxsize=32)
def compile_pattern(pattern):
    """Parse literal text, %fields% and bounded optional groups. No expression evaluator."""
    if len(pattern) > MAX_PATTERN:
        raise PatternError(MAX_PATTERN)
    if pattern and not pattern.strip():
        raise PatternError(0)
    stack = []
    items = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if not char.isprintable():
            raise PatternError(i)
        if char == "\\":
            if pattern[i + 1 : i + 2] not in ("[", "]", "\\", "%"):
                raise PatternError(i)
            i += 1
            items.append(("text", pattern[i]))
        elif char == "%":
            end = pattern.find("%", i + 1)
            if end < 0:
                raise PatternError(i)
            field = pattern[i + 1 : end].lower()
            if field == "track":
                field = "tracknumber"
            if not field:
                items.append(("text", "%"))
            elif field in TITLE_FIELDS:
                items.append(("field", field))
            else:
                raise PatternError(i)
            i = end
        elif char == "[":
            if len(stack) == 8:
                raise PatternError(i)
            stack.append((items, i))
            items = []
        elif char == "]":
            if not stack:
                raise PatternError(i)
            parent, start = stack.pop()
            if all(op == "text" for op, _ in items):
                raise PatternError(start)
            parent.append(("optional", tuple(items)))
            items = parent
        else:
            items.append(("text", char))
        i += 1
    if stack:
        raise PatternError(stack[-1][1])
    return tuple(items)


def title_text(pattern, src, info):
    name = "" if web(src) else os.path.basename(src)
    filename = os.path.splitext(name)[0]
    title = (info.get("title") or "").strip() or filename
    if not pattern:
        return " - ".join(filter(None, (info.get("artist"), title)))

    def render(ops, optional=False):
        parts = []
        for op, key in ops:
            if op == "text":
                value = key
            elif op == "optional":
                value = render(key, True)
            else:
                value = (
                    title
                    if key == "title"
                    else filename
                    if key == "filename"
                    else str(info.get(key) or "").strip()
                )
                if optional and not value:
                    return ""
            parts.append(value[:512])
        return "".join(parts)[:2048]

    return render(compile_pattern(pattern)).strip() or title


def format_title(settings, src, info):
    """An empty result tells the caller to keep the surface's normal presentation."""
    pattern = settings.get("title_pattern")
    return title_text(pattern, src, info) if pattern and src else ""


def normalize_settings(state):
    try:
        compile_pattern(state["title_pattern"])
    except PatternError:
        state["title_pattern"] = ""
    if not 0 <= state["history_days"] <= 36500:
        state["history_days"] = 0
    expire_history(state)
    allowed = {"Queue", "Library", "History", "Favorites", "Playlists"}
    allowed.update("playlist:" + name for name in state["playlists"])
    allowed.update("saved:" + name for name in state["smart_views"])
    from smart import PRESETS

    allowed.update("preset:" + name for name in PRESETS)
    allowed.update(("kind:audio", "kind:video", "kind:stream"))
    state["view_searches"] = {
        key: value
        for key, value in state["view_searches"].items()
        if state["remember_searches"]
        and key in allowed
        and isinstance(value, str)
        and 0 < len(value) <= MAX_QUERY
        and value.isprintable()
    }


# Containers are not codecs. For example, an M4A can contain ALAC or AAC.
_CODECS = {
    "flac": ("FLAC", True),
    "oggflac": ("FLAC", True),
    "oggopus": ("Opus", False),
    "oggvorbis": ("Vorbis", False),
    "aac": ("AAC", False),
    "ac3": ("AC-3", False),
    "monkeysaudio": ("APE", True),
    "trueaudio": ("TTA", True),
    "dsf": ("DSD", True),
}


def codec_info(src, info):
    module = type(info).__module__.rsplit(".", 1)[-1]
    if module == "mp3":
        return f"MP{info.layer}", False
    if module == "mp4":
        codec = info.codec.lower()
        if codec == "alac":
            return "ALAC", True
        if codec.startswith(("mp4a.40.", "mp4a.66", "mp4a.67", "mp4a.68")):
            return "AAC", False
        return codec, None
    if module == "wave" and info.audio_format in (1, 3):
        return "PCM", True
    if module == "asf":
        codec = info.codec_name or info.codec_type
        return codec, True if "lossless" in codec.lower() else None
    if module in ("aiff", "wavpack"):
        # AIFC may be compressed. WavPack hybrid has a separate correction file.
        with open(src, "rb") as stream:
            header = stream.read(28)
        if module == "wavpack" and header.startswith(b"wvpk") and len(header) >= 28:
            return "WavPack", not bool(header[24] & 8)
        if header[8:12] == b"AIFF":
            return "PCM", True
    return _CODECS.get(module, ("", None))


def index_fields(src, tag):
    """Collect extra fields in the existing tag scan, without decoding or probing URLs."""
    fields = {"filesize": os.path.getsize(src)}
    if tag is None:
        return fields
    codec, lossless = codec_info(src, tag.info)
    if codec:
        fields["codec"] = codec
    if lossless is not None:
        fields["lossless"] = lossless
    tags = tag.tags
    if tags is None:
        return fields
    # EasyID3 and EasyMP4 hide podcast fields. Use their parsed raw tags.
    tags = getattr(tags, "_EasyID3__id3", tags)
    tags = getattr(tags, "_EasyMP4Tags__mp4", tags)

    def text(*names):
        for name in names:
            try:
                values = tags.get(name)
            except (KeyError, ValueError):
                # Vorbis comments restrict keys to printable ASCII.
                continue
            if not values:
                continue
            values = getattr(values, "text", values)
            if not isinstance(values, (tuple, list)):
                values = [values]
            value = " / ".join(str(item).strip() for item in values if str(item).strip())
            if value:
                return value[:4096]
        return ""

    composer = text("TCOM", "©wrt", "composer", "WM/Composer")
    if composer:
        fields["composer"] = composer
    feed = text("WFED", "purl", "podcasturl", "podcast_url", "feedurl")
    episode = text("TGID", "egid", "podcastid", "episodeid")
    marker = text("podcast", "TXXX:podcast", "TXXX:PODCAST")
    if feed:
        fields["podcasturl"] = feed
    if episode:
        fields["podcastid"] = episode
    if (
        feed
        or episode
        or tags.get("PCST") is not None
        or tags.get("pcst")
        or (marker and marker.casefold() not in ("0", "no", "false"))
    ):
        fields["podcast"] = marker or text("TALB", "©alb", "album") or "Podcast"
    return fields


def valid_fields(info):
    """Old caches lack the size marker and need one lazy rescan."""
    size = info.get("filesize")
    return (
        type(size) is int
        and 0 <= size < 2**63
        and type(info.get("lossless", False)) is bool
        and all(
            isinstance(info.get(key, ""), str)
            for key in ("codec", "composer", "podcast", "podcastid", "podcasturl")
        )
    )
