"""Register per-user desktop defaults only for explicitly selected formats."""

from gi.repository import Gio, GLib

try:
    from gi.repository import GioUnix
except ImportError:  # GLib before 2.80
    GioUnix = Gio

import launcher

DESKTOP_ID = "linuxwinamp.desktop"

# Preserve the first-run suggestion if the rows move or new formats are added.
# Limit it to music, even for containers such as MPEG-4 and Ogg.
COMMON_AUDIO = frozenset(
    {
        "audio/mpeg",
        "audio/flac",
        "audio/x-wav",
        "audio/vnd.wave",
        "audio/mp4",
        "audio/aac",
        "audio/ogg",
        "audio/x-vorbis+ogg",
        "audio/opus",
        "audio/x-opus+ogg",
        "audio/x-flac+ogg",
        "audio/x-speex+ogg",
        "audio/x-ms-wma",
        "audio/mp2",
        "audio/x-aiff",
        "audio/x-wavpack",
        "audio/x-ape",
    }
)

# File managers choose by content type. Group extensions that the desktop
# cannot reliably tell apart and include both legacy and modern MIME names.
GROUPS = {
    "Audio": (
        ("MP3", ("audio/mpeg",)),
        ("FLAC", ("audio/flac",)),
        ("WAV", ("audio/x-wav", "audio/vnd.wave")),
        ("M4A · ALAC", ("audio/mp4",)),
        ("AAC", ("audio/aac",)),
        (
            "Ogg · OGA · Opus · Speex",
            (
                "audio/ogg",
                "audio/x-vorbis+ogg",
                "audio/opus",
                "audio/x-opus+ogg",
                "audio/x-flac+ogg",
                "audio/x-speex+ogg",
            ),
        ),
        ("WMA", ("audio/x-ms-wma",)),
        ("MP2", ("audio/mp2",)),
        ("AIFF · AIF", ("audio/x-aiff",)),
        ("WavPack · WV", ("audio/x-wavpack",)),
        ("Monkey’s Audio · APE", ("audio/x-ape",)),
        ("Wave64 · W64", ("audio/x-w64",)),
        ("M4B", ("audio/x-m4b",)),
        ("Matroska · MKA", ("audio/x-matroska",)),
        ("AC3", ("audio/ac3",)),
        ("AU · SND", ("audio/basic",)),
        ("VOC", ("audio/x-voc",)),
        ("MOD", ("audio/x-mod",)),
        ("XM", ("audio/x-xm",)),
        ("S3M", ("audio/x-s3m",)),
        ("IT", ("audio/x-it",)),
    ),
    "Playlists": (
        (
            "M3U · M3U8",
            ("audio/x-mpegurl", "application/x-mpegurl", "application/vnd.apple.mpegurl"),
        ),
        ("PLS", ("audio/x-scpls",)),
        ("XSPF", ("application/xspf+xml",)),
        ("WPL", ("application/vnd.ms-wpl",)),
        ("ASX", ("audio/x-ms-asx",)),
    ),
    "Video": (
        ("MP4 · M4V", ("video/mp4",)),
        ("Matroska · MKV", ("video/x-matroska",)),
        ("WebM", ("video/webm",)),
        ("AVI", ("video/x-msvideo", "video/vnd.avi")),
        ("FLV", ("video/x-flv",)),
        ("Ogg · OGV · Theora", ("video/ogg", "video/x-theora+ogg")),
        ("QuickTime · MOV", ("video/quicktime",)),
        ("WMV", ("video/x-ms-wmv",)),
        ("ASF", ("application/vnd.ms-asf", "video/x-ms-asf")),
        ("MPEG · MPG · M2V", ("video/mpeg",)),
        ("MPEG-TS · TS", ("video/mp2t",)),
    ),
}


def installed_app():
    """Only offer the installed player, never a transient preview or an arbitrary path."""
    if launcher.PREVIEW:
        return None
    try:
        app = GioUnix.DesktopAppInfo.new(DESKTOP_ID)
    except (TypeError, GLib.Error):
        # PyGObject raises TypeError for a NULL constructor return, e.g.
        # running the source checkout before installing its desktop entry.
        return None
    if (
        app
        and app.get_name() == launcher.APP_TITLE
        and (app.supports_uris() or app.supports_files())
    ):
        return app
    return None


def current_app(mime):
    return Gio.AppInfo.get_default_for_type(mime, False)


def apply_defaults(mime_types):
    """Set only the user's explicit choices and report failures, including desktop overrides."""
    requested = tuple(dict.fromkeys(mime_types))
    if not requested:
        return ()
    app = installed_app()
    if not app:
        return requested
    failed = []
    for mime in requested:
        if mime not in launcher.MIME_TYPES:
            failed.append(mime)
            continue
        try:
            if app.set_as_default_for_type(mime):
                owner = current_app(mime)
                if owner and owner.get_id() == DESKTOP_ID:
                    continue
        except GLib.Error:
            pass
        failed.append(mime)
    return tuple(failed)
