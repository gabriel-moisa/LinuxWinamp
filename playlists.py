"""Portable playlist formats and path resolution. Imports never rewrite a source list."""

import codecs
import errno
import os
import re
import tempfile
import unicodedata
from copy import deepcopy
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote, urljoin
from xml.etree import ElementTree as ET

from PyQt6.QtCore import QIODevice, QSaveFile, QThread, QUrl

XML_LISTS = {"xspf", "asx", "wpl", "b4s"}
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
LISTS = {"m3u", "m3u8", "pls", *XML_LISTS}
WRITABLE = {"m3u", "m3u8", "pls", "xspf"}
DRIVE = re.compile(r"^[A-Za-z]:/")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def music_folder():
    """Create the user's music folder lazily on the first open or save."""
    folder = Path.home() / "Music"
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder


def music_location(name=""):
    """Starting location for file pickers. A blocked Music path must not trap the UI."""
    try:
        folder = music_folder()
    except OSError:
        folder = Path.home()
    return str(folder / name) if name and Path(name).name == name and name != ".." else str(folder)


def playlist_stem(name):
    """Make a visible, single filename from an arbitrary saved playlist title."""
    stem = CONTROL.sub(" ", name).replace("/", "-").replace("\\", "-").strip(" .")
    # Leave room for a numbered suffix and extension on byte-limited filesystems.
    return stem.encode("utf-8")[:200].decode("utf-8", "ignore").rstrip(" .") or "LinxAmp"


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


def music_input(src):
    """A bare filename may live in Music. Explicit paths always win."""
    path = Path(src).expanduser()
    if path.name and str(src) == path.name and not os.path.lexists(path):
        candidate = Path.home() / "Music" / path
        if candidate.exists():
            return candidate
    return path


def normalize(src, base=None):
    if web(src):
        if not valid_stream(src):
            raise ValueError("Invalid stream URL")
        return src
    if src.lower().startswith("file:"):
        src = QUrl(src).toLocalFile()
    if not src or "\x00" in src:
        raise ValueError("Invalid media path")
    path = music_input(src) if base is None else Path(src)
    return os.path.abspath((base or Path.cwd()) / path)


def key(text):
    return unicodedata.normalize("NFC", text).casefold()


class LocalPaths:
    """Resolve Windows paths relative to a copied playlist or its music folder."""

    def __init__(self, parent):
        self.parent = parent.absolute()
        self.folder = str(self.parent)
        self.directories = {}

    def match(self, parts):
        path = self.parent
        for part in parts:
            if part in ("", ".", ".."):
                path = path / part
                continue
            exact = path / part
            if path not in self.directories:
                if exact.exists():
                    path = exact
                    continue
                entries = {}
                try:
                    for child in path.iterdir():
                        folded = key(child.name)
                        # Avoid guessing between files differing only by case.
                        entries[folded] = child if folded not in entries else None
                except OSError:
                    return None
                self.directories[path] = entries
            entries = self.directories[path]
            folded = key(part)
            path = entries.get(folded)
            if path is None:
                if folded not in entries or not exact.exists():
                    return None
                path = exact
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
        if "\\" in entry:
            literal = os.path.join(self.folder, entry)
            if os.path.isfile(literal):
                return os.path.abspath(literal)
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
            # A portable playlist usually has the exact spelling already.
            # One file check avoids walking every directory of every row.
            local = os.path.join(self.folder, entry)
            if os.path.isfile(local):
                return os.path.abspath(local)
            found = self.match(Path(entry).parts)
            if found:
                return os.path.abspath(found)
        return os.path.abspath(os.path.join(self.folder, entry))

    def alternative(self, entries, *, uri):
        # Alternate locations describe one track. Keep a missing path for
        # manual relocation only when none of the alternatives is usable.
        missing = None
        for entry in entries:
            src = self.resolve(entry, uri=uri)
            if src:
                if len(entries) == 1 or web(src) or os.path.isfile(src):
                    return src
                missing = missing or src
        return missing


def decode(raw):
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return raw.decode("utf-32")
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    if raw.startswith(b"<?xml"):
        hint = re.match(rb"""(?i)<\?xml[^>]*\bencoding\s*=\s*['"]([\w.-]+)['"]""", raw[:512])
        if hint:
            try:
                return raw.decode(hint[1].decode("ascii"))
            except (LookupError, UnicodeError):
                pass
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


def xml_track(node, kind):
    if kind == "wpl":
        attrs = {name.casefold(): value for name, value in node.attrib.items()}
        return [attrs.get("src", "")], attrs.get("title", "")
    locations, title = [], ""
    if kind == "b4s":
        locations = [v for k, v in node.attrib.items() if k.casefold() == "playstring"]
    title_tag = "name" if kind == "b4s" else "title"
    for child in node:
        tag = child.tag.rsplit("}", 1)[-1].casefold()
        if tag == title_tag:
            title = child.text or ""
        elif kind == "xspf" and tag == "location" and child.text:
            src = child.text.strip()
            if src and XML_BASE in child.attrib and not SCHEME.match(src):
                try:
                    src = urljoin(child.get(XML_BASE), src)
                except ValueError:
                    continue
            if src:
                locations.append(src)
        elif kind == "asx" and tag == "ref":
            locations.extend(v for k, v in child.attrib.items() if k.casefold() == "href")
    return locations, title


def xml_entries(text, kind, path, resolver):
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", text, re.IGNORECASE):
        raise ValueError("Unsupported playlist declaration")
    if kind == "asx":
        # Some Windows exporters put query strings in attributes without escaping &.
        text = re.sub(r"&(?![\w#]+;)", "&amp;", text)
    record = {"xspf": "track", "asx": "entry", "b4s": "entry", "wpl": "media"}[kind]
    bases = [path.absolute().as_uri()] if kind == "xspf" and "xml:base" in text else []
    events = ("start", "end") if bases or kind == "asx" else ("end",)
    parser = ET.XMLPullParser(events)
    inside_entry = False
    # Clear each XML record after extracting its fields. Publish the compact
    # list only after parsing the closing tag, even for a multi-MB playlist.
    rows = []
    try:
        for start in range(0, len(text), 65536):
            parser.feed(text[start : start + 65536])
            for event, node in parser.read_events():
                tag = node.tag.rsplit("}", 1)[-1].casefold()
                if event == "start":
                    if bases:
                        base = bases[-1]
                        if XML_BASE in node.attrib:
                            base = urljoin(base, node.get(XML_BASE))
                        bases.append(base)
                        if tag == "location":
                            node.set(XML_BASE, base)
                    elif kind == "asx" and tag == "entry":
                        inside_entry = True
                    continue
                if bases:
                    bases.pop()
                if tag == record:
                    locations, title = xml_track(node, kind)
                    inside_entry = False
                elif kind == "asx" and tag == "ref" and not inside_entry:
                    locations = [v for k, v in node.attrib.items() if k.casefold() == "href"]
                    title = ""
                else:
                    continue
                src = resolver.alternative(locations, uri=kind == "xspf")
                if src:
                    rows.append((src, title))
                node.clear()
        parser.close()
    except ET.ParseError as exc:
        raise ValueError(str(exc)) from exc
    return rows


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
    # PLS allows shuffled keys. Drop the source text before resolving paths
    # and release each entry as its values move into the queue.
    return ((files.pop(number), titles.pop(number, "")) for number in sorted(files))


def clean_title(value):
    return " ".join(CONTROL.sub(" ", value).split())[:512]


def read_playlist(path, *, station_names=None):
    path = Path(path)
    kind = ext(path)
    text = decode(path.read_bytes())
    resolver = LocalPaths(path.parent)
    if kind in XML_LISTS:
        entries = xml_entries(text, kind, path, resolver)
    else:
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        if kind == "pls":
            lines = pls_entries(text)
        elif re.search(r"(?im)^[ \t]*#EXT-X-", text):
            # GStreamer handles adaptive playlists as one stream.
            yield str(path)
            return
        else:
            lines = m3u_entries(text)
        entries = ((resolver.resolve(entry), title) for entry, title in lines)
    del text
    for src, title in entries:
        if src:
            if station_names is not None and title and web(src):
                name = clean_title(title)
                if name:
                    station_names[src] = name
            yield src


def export_location(src, prefix, *, uri):
    if web(src):
        if not valid_stream(src):
            raise ValueError("Invalid stream URL")
        return src
    if src.startswith(prefix):
        # A leading ./ keeps filenames like #1.mp3 or a:b.mp3 unambiguous.
        relative = "./" + src[len(prefix) :]
        if uri:
            return quote(relative)
        if "\n" not in relative and "\r" not in relative and relative.rstrip() == relative:
            return relative
        # A plain M3U/PLS line cannot preserve line breaks or trailing spaces.
        return "file:" + quote(relative)
    if uri or "\n" in src or "\r" in src or src.rstrip() != src:
        return Path(src).absolute().as_uri()
    return src


def playlist_lines(kind, parent, rows, lookup, station_names=None, *, titles=None):
    # Include the directory separator so /Music-v2 never matches /Music/.
    prefix = os.path.join(parent, "")

    def tags(index, src):
        entry = titles.get(str(index)) if titles else None
        if entry and entry[0] == src:
            return {**lookup.get(src, {}), "title": entry[1]}
        if station_names and src in station_names and src not in lookup:
            return {"title": station_names[src]}
        return lookup.get(src, {})

    if kind == "xspf":
        yield '<?xml version="1.0" encoding="utf-8"?>'
        yield '<playlist version="1" xmlns="http://xspf.org/ns/0/"><trackList>'
        for index, src in enumerate(rows):
            location = escape(export_location(src, prefix, uri=True), quote=False)
            parts = [f"<track><location>{location}</location>"]
            info = tags(index, src)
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
        location = export_location(src, prefix, uri=False)
        info = tags(i - 1, src)
        title = ""
        if info:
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


def publish_copy(staged, path):
    """Only claim unused names, including on volumes without hard links."""
    try:
        os.link(staged, path)
    except OSError as error:
        if error.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS):
            raise
        # Reserve the name exclusively before the rename on FAT or a share.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            staged.replace(path)
        except OSError:
            if os.path.samestat(os.fstat(fd), path.lstat()):
                path.unlink()
            raise
        finally:
            os.close(fd)
    else:
        staged.unlink()


def write_playlist_copy(name, rows, station_names, saved, *, titles=None):
    """Update an unmodified player-owned M3U8, or publish a fresh private file."""
    folder = music_folder()
    stem = playlist_stem(name)

    def target(number):
        suffix = f" ({number})" if number > 1 else ""
        return folder / f"{stem}{suffix}.m3u8"

    # Stage on the destination volume. Radio URLs can contain private tokens.
    with tempfile.TemporaryDirectory(prefix=".linxamp-", dir=folder) as directory:
        staged = Path(directory) / "playlist"
        with staged.open("w", encoding="utf-8") as output:
            os.fchmod(output.fileno(), 0o600)
            for line in playlist_lines("m3u8", folder, rows, {}, station_names, titles=titles):
                output.write(line + "\n")
            output.flush()
            os.fsync(output.fileno())

        # Reconstruct the name from a number. Never follow a saved path.
        if (
            isinstance(saved, list)
            and len(saved) == 6
            and all(type(value) is int for value in saved)
            and 1 <= saved[0] <= 9999
        ):
            path = target(saved[0])
            if not path.is_symlink() and destination_state(path) == tuple(saved[1:]):
                staged.replace(path)
                return [saved[0], *destination_state(path)]
        for number in range(1, 10000):
            path = target(number)
            try:
                publish_copy(staged, path)
            except FileExistsError:
                continue
            return [number, *destination_state(path)]
        raise FileExistsError(target(1))


def export_list(path, rows, lookup=None, *, original=None, station_names=None, titles=None):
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
        for line in playlist_lines(kind, parent, rows, lookup or {}, station_names, titles=titles):
            block.extend(line.encode("utf-8"))
            block.append(10)
            if len(block) >= 32768:
                if output.write(block) != len(block):
                    raise OSError(output.errorString())
                block.clear()
                # Cached writes can return without the UI thread getting
                # the GIL for a whole frame. Yield after each large chunk.
                QThread.usleep(0)
        if block and output.write(block) != len(block):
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

    def __init__(self, path, rows, lookup, station_names=None, *, titles=None):
        super().__init__()
        self.path = path
        self.original = destination_state(path)
        self.rows = rows.copy()
        self.lookup = lookup.copy()
        self.station_names = station_names.copy() if station_names else None
        self.titles = deepcopy(titles)
        self.error = ""

    def run(self):
        try:
            export_list(
                self.path,
                self.rows,
                self.lookup,
                original=self.original,
                station_names=self.station_names,
                titles=self.titles,
            )
        except FileExistsError:
            self.error = "File changed"
        except (OSError, ValueError, OverflowError) as err:
            self.error = str(err)
