"""Exercise the installed player on both sides of a disposable 0.2.0 upgrade."""

import json
import os
import shutil
import sys
from pathlib import Path


def main():
    if not sys.flags.isolated or os.environ.get("LINUXWINAMP_TEST_SINK") != "1":
        raise SystemExit("Run through the isolated packaging test.")
    action, folder = sys.argv[1:]
    root = Path(folder)
    if (
        not root.is_absolute()
        or root.parent != Path("/tmp")
        or not root.name.startswith("upgrade-")
    ):
        raise SystemExit("Use a new private fixture under /tmp.")
    if action == "seed":
        root.mkdir(mode=0o700)
    elif action != "check" or not (root / "expected.json").is_file():
        raise SystemExit("Missing baseline profile.")
    os.environ["XDG_CONFIG_HOME"] = str(root)
    install = Path("/usr/share/linuxwinamp")
    sys.path.insert(0, str(install))
    from launcher import VERSION
    from media import DEMO
    from state import StateStore, config_path, defaults

    assert Path(DEMO).parent == install and config_path().parent.parent == root
    song = root / "Fără spațiu liber 音楽.mp3"
    source = str(song)
    store = StateStore(config_path())
    previous = root / "expected.json"
    if action == "seed":
        assert VERSION == "0.2.0"
        shutil.copyfile(DEMO, song)
        stations = {f"https://radio.invalid/{i}": f"Station {i}" for i in range(5000)}
        first = next(iter(stations))
        tracks = [source, DEMO, source]
        state = defaults()
        state.update(
            queue=tracks,
            index=1,
            library=[DEMO, source, first],
            favorites=[source, first],
            history=[first, source],
            playlist="Muzică",
            playlists={"Muzică": tracks.copy(), "Radio": list(stations)},
            station_names=stations,
            theme="Dark",
            lang="fr",
            balance=7,
            repeat="Playlist",
            volume=63,
            eq=[2] * 11,
            columns=["title", "length", "genre"],
            hide_empty_columns=False,
            window_size=[700, 640],
        )
        store.load()
        store.write(state)
        loaded = store.load()
        assert loaded == state and store.catalog_path.is_file()
        previous.write_text(json.dumps(loaded), encoding="utf-8")
        print("Created a 0.2.0 profile with duplicate queue rows and 5,000 named stations.")
        return

    from PyQt6.QtGui import QIcon, QImageReader
    from PyQt6.QtTest import QTest

    from linuxwinamp import Window, application
    from smart import PRESETS

    expected = json.loads(previous.read_bytes())
    loaded = store.load()
    assert not store.damaged and not store.recovered
    for key, value in expected.items():
        assert loaded[key] == value, key
    for key in ("ratings", "statistics", "smart_views", "watched_folders"):
        assert loaded[key] == {}, key
    assert not loaded["watch_startup"] and loaded["watch_minutes"] == 0
    assert loaded["entry_titles"] == {}
    assert not any(loaded[k] for k in ("request_q", "request_keep", "request_middle"))
    assert store.catalog_path.is_file()
    app = application()
    assert b"svg" in [bytes(name) for name in QImageReader.supportedImageFormats()]
    assert not QIcon(str(install / "linuxwinamp.svg")).pixmap(32).isNull()
    assert not app.windowIcon().pixmap(32).isNull()
    window = Window()
    try:
        window.show()
        window.switch("Library")
        window.rate([source], 4)
        window.s["smart_views"]["Stars"] = PRESETS["Liked but overlooked"]
        window.library_bar.picker.use(("saved", "Stars"))
        for _ in range(200):
            if window.restorer is None and window.visible == [1]:
                break
            QTest.qWait(20)
        assert window.visible == [1]
        assert window.queue == expected["queue"] and window.index == 1
        assert window.engine.current is None
        assert not window.watcher.busy
        window.set_entry_titles("", {"2": [source, "Reprise"]})
        window.toggle_requests([2])
        window.s["request_q"] = True
        assert window.requests.pending == [2]
        assert window.entry_override(0, queue=True) == ""
        assert window.entry_override(2, queue=True) == "Reprise"
    finally:
        window.shutdown()
        window.hide()
        window.deleteLater()
        QTest.qWait(30)
        app.processEvents()
    saved = store.load()
    assert not store.damaged and not store.recovered and store.backup.is_file()
    for key, value in expected.items():
        assert saved[key] == value, key
    assert saved["ratings"] == {source: 4}
    assert saved["entry_titles"] == {"": {"2": [source, "Reprise"]}}
    assert saved["request_q"] and "requests" not in saved
    assert saved["smart_views"] == {"Stars": PRESETS["Liked but overlooked"]}
    assert song.read_bytes() == Path(DEMO).read_bytes()
    print(f"Installed upgrade 0.2.0 to {VERSION} preserved all previous settings and collections.")


if __name__ == "__main__":
    main()
