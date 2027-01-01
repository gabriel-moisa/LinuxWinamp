"""Install a user-approved AppImage release next to a retained previous copy."""

import hashlib
import hmac
import os
import re
import stat
import tempfile
import urllib.request
from pathlib import Path

BASE = "https://github.com/gabriel-moisa/LinxAmp/releases/download"
LIMIT = 1024**3


def candidate(info, version):
    if not os.environ.get("APPIMAGE") or not os.environ.get("LINXAMP_PORTABLE"):
        return None
    path = Path(os.environ["APPIMAGE"])
    if not path.is_absolute() or path.suffix != ".AppImage" or path.is_symlink():
        return None
    try:
        st = path.stat()
        if st.st_uid != os.getuid() or not stat.S_ISREG(st.st_mode):
            return None
    except OSError:
        return None
    name = f"LinxAmp-{version}-x86_64.AppImage"
    assets = info.get("assets")
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict) or asset.get("name") != name:
                continue
            digest = asset.get("digest")
            if isinstance(digest, str) and re.fullmatch("sha256:[a-f0-9]{64}", digest):
                return path, st.st_ino, f"{BASE}/v{version}/{name}", digest[7:]
    return None


def replace(path, inode, url, expected):
    digest = hashlib.sha256()
    if not url.startswith(BASE + "/"):
        raise ValueError("Invalid asset URL")
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)  # noqa: SIM115 - closed before atomic replacement
    temp = Path(stream.name)
    try:
        with stream as out, urllib.request.urlopen(url, timeout=30) as reply:
            if not reply.geturl().startswith("https://"):
                raise ValueError("Invalid redirect")
            while chunk := reply.read(1024 * 1024):
                if out.tell() + len(chunk) > LIMIT:
                    raise ValueError("Oversized download")
                out.write(chunk)
                digest.update(chunk)
            out.flush()
            os.fsync(out.fileno())
        if not hmac.compare_digest(expected, digest.hexdigest()):
            raise ValueError("SHA-256 mismatch")
        if path.lstat().st_ino != inode:
            raise ValueError("AppImage changed")
        temp.chmod(0o755)
        previous = path.with_name(path.name + f".previous-{inode}")
        os.link(path, previous, follow_symlinks=False)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
