"""Shared freedesktop entry for system packages and per-user installations."""

import sys

VERSION = "0.1.2"

MIME_TYPES = (
    "audio/mpeg",
    "audio/mp2",
    "audio/flac",
    "audio/ogg",
    "audio/opus",
    "audio/x-opus+ogg",
    "audio/x-flac+ogg",
    "audio/x-speex+ogg",
    "audio/x-wav",
    "audio/vnd.wave",
    "audio/x-wavpack",
    "audio/x-ape",
    "audio/x-aiff",
    "audio/basic",
    "audio/mp4",
    "audio/x-m4b",
    "audio/x-matroska",
    "audio/aac",
    "audio/ac3",
    "audio/x-ms-wma",
    "audio/x-mod",
    "audio/x-xm",
    "audio/x-s3m",
    "audio/x-it",
    "audio/x-vorbis+ogg",
    "audio/x-mpegurl",
    "application/x-mpegurl",
    "application/vnd.apple.mpegurl",
    "audio/x-scpls",
    "application/xspf+xml",
    "application/vnd.ms-wpl",
    "audio/x-ms-asx",
    "video/mp4",
    "video/webm",
    "video/x-matroska",
    "video/x-msvideo",
    "video/vnd.avi",
    "video/x-flv",
    "video/ogg",
    "video/x-theora+ogg",
    "video/quicktime",
    "video/x-ms-wmv",
    "video/mpeg",
    "video/mp2t",
)


def cli_info(option, script):
    print(f"LinuxWinamp {VERSION} · {script}")
    if option != "--version":
        print("""
Usage
  linuxwinamp [FILE | FOLDER | URL | SKIN.wsz] ...
  linuxwinamp --import-playlist PLAYLIST ...
  linuxwinamp --version
  linuxwinamp --help

Import saves named playlists without replacing the queue.
Press F1 in the running player for its version and keyboard shortcuts.
""")


def desktop_entry(executable):
    if any(c in executable for c in "\n\r"):
        raise ValueError("Invalid launcher path")
    # Desktop files decode string escapes before splitting Exec into arguments.
    executable = "".join(("\\" if c in '\\"$`' else "") + c for c in executable)
    executable = executable.replace("\\", "\\\\").replace("%", "%%")
    mime_types = ";".join(MIME_TYPES)
    return f"""[Desktop Entry]
Type=Application
Name=LinuxWinamp
GenericName=Media Player
GenericName[ro]=Player multimedia
Comment=Play music, videos and radio
Comment[ro]=Ascultă muzică, urmărește videoclipuri și redă posturi radio
Exec="{executable}" %U
Icon=linuxwinamp-bolt
Terminal=false
StartupWMClass=linuxwinamp
Categories=AudioVideo;Audio;Player;
MimeType={mime_types};
Keywords=LinuxWinamp;Music;Video;Radio;Playlist;Equalizer;
"""


if __name__ == "__main__":
    print(desktop_entry(sys.argv[1]), end="")
