import hashlib
import io
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import portable_update


class TestAppImage(unittest.TestCase):
    def test_verified_upgrade_preserves_previous_and_rejects_bad_download(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "My Player.AppImage"
        path.write_bytes(b"old")
        self.enterContext(patch.dict(os.environ, APPIMAGE=str(path), LINXAMP_PORTABLE="1"))
        digest = hashlib.sha256(b"new").hexdigest()
        info = {"assets": [{"name": "LinxAmp-1.0.0-x86_64.AppImage", "digest": "sha256:" + digest}]}
        self.assertIsNone(portable_update.candidate(info, "1.1.0"))
        target = portable_update.candidate(info, "1.0.0")
        for payload in (b"incorrect", b"new"):
            stream = io.BytesIO(payload)
            stream.geturl = lambda: target[2]
            with patch("urllib.request.urlopen", return_value=stream):
                if payload == b"new":
                    portable_update.replace(*target)
                else:
                    with self.assertRaises(ValueError):
                        portable_update.replace(*target)
                    self.assertEqual(path.read_bytes(), b"old")
        self.assertEqual(path.read_bytes(), b"new")
        self.assertEqual(next(path.parent.glob("*.previous-*")).read_bytes(), b"old")
