import os
from unittest.mock import patch

import linux_plugins
from test_linxamp import WindowCase, wait_for


class TestLinuxPlugins(WindowCase):
    def test_explicit_plugin_only(self):
        path = self.root / "Example.linxamp-plugin"
        path.write_text("""#!/usr/bin/python3
import sys,json,os
request=json.load(sys.stdin)
assert request["api"]==1 and "LASTFM_SECRET" not in os.environ
print(json.dumps({"api":1,"action":"volume","value":33}))
""")
        path.chmod(0o777)
        with patch.dict(os.environ, LINXAMP_PLUGIN_DIR=str(self.root), LASTFM_SECRET="private"):
            self.assertEqual(list(linux_plugins.plugins()), [])
            path.chmod(0o700)
            linux_plugins.launch(self.w, path)
            wait_for(lambda: self.w.active_plugin is None)
            self.assertEqual(self.w.s["volume"], 33)

    def test_unrecognized_messages(self):
        for data in (
            b"[]",
            b"not-json",
            b'{"api":1,"action":"volume","value":400}',
            b'{"api":1,"action":"exec"}',
        ):
            with self.assertRaises(ValueError):
                linux_plugins.respond(self.w, data)
