"""Portable playlist formats and path resolution. Imports never rewrite a source list."""

import codecs
import os
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET

from PyQt6.QtCore import QIODevice, QSaveFile, QThread, QUrl

XML_LISTS = {"xspf", "asx", "wpl", "b4s"}
LISTS = {"m3u", "m3u8", "pls", *XML_LISTS}
WRITABLE = {"m3u", "m3u8", "pls", "xspf"}
DRIVE = re.compile(r"^[A-Za-z]:/")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def web(src):
    return src[:8].lower().startswith(("http://", "https://"))


def valid_stream(src):
    """Validate an HTTP(S) address without rewriting its signed path or query."""
    url = QUrl(src)
    return bool(
        url.isValid()
        and url.scheme() in ("http", "https")
        and url.host()
        and src.rstrip() == src
        and not CONTROL.search(src)
    )


def ext(src):
    return Path(src).suffix.lstrip(".").lower()


def normalize(src, base=None):
    if web(src):
        if not valid_stream(src):
            raise ValueError("Invalid stream URL")
        return src
    if src.lower().startswith("file:"):
        src = QUrl(src).toLocalFile()
    if not src or "\x00" in src:
        raise ValueError("Invalid media path")
    path = Path(src)
    if base is None:
        path = path.expanduser()
    return os.path.abspath((base or Path.cwd()) / path)


def key(text):
    return unicodedata.normalize("NFC", text).casefold()


class LocalPaths:
    """Resolve Windows paths relative to a copied playlist or its music folder."""

    def __init__(self, parent):
        self.parent = parent
        self.directories = {}

    def match(self, parts):
        path = self.parent
        for part in parts:
            if part in ("", ".", ".."):
                path = path / part
                continue
            exact = path / part
            if exact.exists():
                path = exact
                continue
            if path not in self.directories:
                entries = {}
                try:
                    for child in path.iterdir():
                        folded = key(child.name)
                        # Avoid guessing between files differing only by case.
                        entries[folded] = child if folded not in entries else None
                except OSError:
                    return None
                self.directories[path] = entries
            path = self.directories[path].get(key(part))
            if path is None:
                return None
        return str(path.absolute()) if path.is_file() else None

    def resolve(self, entry, uri=False):
        entry = entry.strip()
        if len(entry) >= 2 and entry[0] == entry[-1] == '"':
            entry = entry[1:-1]
        if not entry or "\x00" in entry:
            return None
        if web(entry):
            return entry if valid_stream(entry) else None
        if entry.lower().startswith("file:"):
            value = QUrl(entry)
            if value.host().casefold() == "localhost":
                value.setHost("")
            entry = value.toLocalFile()
            if re.match(r"^/[a-zA-Z]:/", entry):
                entry = entry[1:]
        elif uri:
            entry = unquote(entry)
        if not entry or "\x00" in entry:
            return None
        # A backslash can be a literal filename character on Linux.
        if "\\" in entry and (self.parent / entry).is_file():
            return normalize(entry, self.parent)
        entry = entry.replace("\\", "/")
        network = entry.startswith("//")
        if DRIVE.match(entry) or network:
            parts = [p for p in entry.split("/") if p and p not in (".", "..")][1:]
            if not parts:
                return None
            for i in range(len(parts)):
                found = self.match(parts[i:])
                if found:
                    return found
            # Keep an unavailable Windows location identifiable for manual relocation.
            if network:
                entry = entry.lstrip("/")
        elif SCHEME.match(entry):
            return None
        elif not entry.startswith("/"):
            found = self.match(Path(entry).parts)
            if found:
                return os.path.abspath(found)
        return normalize(entry, self.parent)


def decode(raw):
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return raw.decode("utf-32")
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        hint = re.search(rb"(?i)(?:^|[\r\n])#EXTENC:[ \t]*([\w-]+)", raw[:512])
        if hint:
            try:
                return raw.decode(hint[1].decode("ascii"))
            except (LookupError, UnicodeError):
                pass
        return raw.decode("cp1252", errors="replace")


def xml_entries(text, kind):
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", text, re.IGNORECASE):
        raise ValueError("Unsupported playlist declaration")
    if kind == "asx":
        # Some Windows exporters put query strings in attributes without escaping &.
        text = re.sub(r"&(?![\w#]+;)", "&amp;", text)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(str(exc)) from exc
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1].casefold()
        if kind == "xspf" and tag == "track":
            for location in node.iterfind("{*}location"):
                if location.text and location.text.strip():
                    yield location.text, node.findtext("{*}title") or ""
                    break
        elif (kind, tag) in (("asx", "ref"), ("wpl", "media"), ("b4s", "entry")):
            attr = {"asx": "href", "wpl": "src", "b4s": "playstring"}[kind]
            for name, value in node.attrib.items():
                if name.casefold() == attr:
                    yield value, ""


def m3u_title(line):
    # Extended M3U attributes such as tvg-name="News, Europe" precede the
    # delimiter. Everything after that delimiter is a literal station name.
    prefix, _, title = line.partition(",")
    if '"' not in prefix and "'" not in prefix:
        return title
    delimiter = None
    for i, char in enumerate(line):
        if delimiter:
            if char == delimiter and line[i - 1] != "\\":
                delimiter = None
        elif char in "\"'":
            delimiter = char
        elif char == ",":
            return line[i + 1 :]
    return ""


def m3u_entries(text):
    title = ""
    for match in re.finditer(r"[^\n]+", text):
        line = match[0].strip()
        if line[:8].upper() == "#EXTINF:":
            title = m3u_title(line)
        elif line and not line.startswith("#"):
            yield line, title
            title = ""


def pls_entries(text):
    files, titles = {}, {}
    for match in re.finditer(r"(?im)^[ \t]*(file|title)([0-9]{1,9})[ \t]*=(.*)$", text):
        field = files if match[1].casefold() == "file" else titles
        field[int(match[2])] = match[3]
    for number in sorted(files):
        yield files[number], titles.get(number, "")


def clean_title(value):
    return " ".join(CONTROL.sub(" ", value).split())[:512]


def read_playlist(path, *, station_names=None):
    path = Path(path)
    kind = ext(path)
    text = decode(path.read_bytes())
    resolver = LocalPaths(path.parent)
    if kind in XML_LISTS:
        entries = xml_entries(text, kind)
    else:
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        if kind == "pls":
            entries = pls_entries(text)
        elif re.search(r"(?im)^[ \t]*#EXT-X-", text):
            # GStreamer handles adaptive playlists as one stream.
            yield str(path)
            return
        else:
            entries = m3u_entries(text)
    for entry, title in entries:
        src = resolver.resolve(entry, uri=kind == "xspf")
        if src:
            if station_names is not None and title and web(src):
                name = clean_title(title)
                if name:
                    station_names[src] = name
            yield src


def export_location(src, parent, *, uri):
    if web(src):
        if not valid_stream(src):
            raise ValueError("Invalid stream URL")
        return src
    song = Path(src)
    if song.is_relative_to(parent):
        # A leading ./ keeps filenames like #1.mp3 or a:b.mp3 unambiguous.
        relative = "./" + song.relative_to(parent).as_posix()
        if uri:
            return quote(relative)
        if "\n" not in relative and "\r" not in relative and relative.rstrip() == relative:
            return relative
    if uri or "\n" in src or "\r" in src or src.rstrip() != src:
        return song.as_uri()
    return src


def playlist_lines(kind, parent, rows, lookup, station_names=None):
    def tags(src):
        if station_names and src in station_names and src not in lookup:
            return {"title": station_names[src]}
        return lookup.get(src, {})

    if kind == "xspf":
        yield '<?xml version="1.0" encoding="utf-8"?>'
        yield '<playlist version="1" xmlns="http://xspf.org/ns/0/"><trackList>'
        for src in rows:
            location = escape(export_location(src, parent, uri=True), quote=False)
            parts = [f"<track><location>{location}</location>"]
            info = tags(src)
            for key, tag in (("title", "title"), ("artist", "creator"), ("album", "album")):
                if info.get(key):
                    value = escape(clean_title(info[key]), quote=False)
                    parts.append(f"<{tag}>{value}</{tag}>")
            if info.get("length"):
                parts.append(f"<duration>{round(info['length'] * 1000)}</duration>")
            yield "".join(parts) + "</track>"
        yield "</trackList></playlist>"
        return

    yield "[playlist]" if kind == "pls" else "#EXTM3U"
    i = 0
    for i, src in enumerate(rows, 1):
        location = export_location(src, parent, uri=False)
        info = tags(src)
        title = clean_title(" - ".join(filter(None, (info.get("artist"), info.get("title")))))
        length = round(info["length"]) if info.get("length") else -1
        if kind == "pls":
            yield f"File{i}={location}"
            if title:
                yield f"Title{i}={title}"
                yield f"Length{i}={length}"
        else:
            if title:
                yield f"#EXTINF:{length},{title}"
            yield location
    if kind == "pls":
        yield f"NumberOfEntries={i}"
        yield "Version=2"


def destination_state(path):
    try:
        stat = Path(path).stat()
    except FileNotFoundError:
        return ()
    return stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size


def export_list(path, rows, lookup=None, *, original=None, station_names=None):
    kind = ext(path)
    if kind not in WRITABLE:
        raise ValueError("Unsupported playlist format")
    if original is None:
        original = destination_state(path)
    parent = Path(path).absolute().parent
    output = QSaveFile(str(path))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    try:
        block = bytearray()
        for line in playlist_lines(kind, parent, rows, lookup or {}, station_names):
            block.extend(line.encode("utf-8"))
            block.append(10)
            if len(block) >= 65536:
                if output.write(bytes(block)) != len(block):
                    raise OSError(output.errorString())
                block.clear()
        if block and output.write(bytes(block)) != len(block):
            raise OSError(output.errorString())
        if destination_state(path) != original:
            raise FileExistsError(path)
    except Exception:
        output.cancelWriting()
        raise
    if not output.commit():
        raise OSError(output.errorString())


class PlaylistWriter(QThread):
    """The queue and index may change during export. Tag records are replaced as a unit."""

    def __init__(self, path, rows, lookup, station_names=None):
        super().__init__()
        self.path = path
        self.original = destination_state(path)
        self.rows = rows.copy()
        self.lookup = lookup.copy()
        self.station_names = station_names.copy() if station_names else None
        self.error = ""

    def run(self):
        try:
            export_list(
                self.path,
                self.rows,
                self.lookup,
                original=self.original,
                station_names=self.station_names,
            )
        except FileExistsError:
            self.error = "File changed"
        except (OSError, ValueError, OverflowError) as err:
            self.error = str(err)
