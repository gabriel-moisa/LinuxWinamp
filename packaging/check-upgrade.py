"""Exercise the installed player on a clean profile and a disposable upgrade."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path


def main():
    if not sys.flags.isolated or os.environ.get("LINXAMP_TEST_SINK") != "1":
        raise SystemExit("Run through the isolated packaging test.")
    action, folder = sys.argv[1:]
    root = Path(folder)
    if (
        not root.is_absolute()
        or root.parent != Path("/tmp")
        or not root.name.startswith("upgrade-")
    ):
        raise SystemExit("Use a new private fixture under /tmp.")
    if action in ("seed", "fresh"):
        root.mkdir(mode=0o700)
    elif action != "check" or not (root / "expected.json").is_file():
        raise SystemExit("Missing baseline profile.")
    os.environ["XDG_CONFIG_HOME"] = str(root)
    install = Path("/usr/share") / ("linuxwinamp" if action == "seed" else "linxamp")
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
        assert VERSION in (
            "0.2.0",
            "0.3.1",
            "0.4.2",
            "0.4.3",
            "0.4.4",
            "0.4.5",
            "0.5.0",
            "0.5.1",
            "0.5.2",
        )
        shutil.copyfile(DEMO, song)
        (root / "song.sha256").write_text(hashlib.sha256(song.read_bytes()).hexdigest())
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
        if VERSION != "0.2.0":
            from smart import PRESETS

            state.update(
                ratings={source: 2},
                smart_views={"Old stars": PRESETS["Liked but overlooked"]},
                skin_scale=125,
                skin_module_scales={"eq": 167},
            )
        if VERSION in ("0.4.2", "0.4.3", "0.4.4", "0.4.5", "0.5.0", "0.5.1", "0.5.2"):
            state.update(modern_lcd="vu", modern_width=807, modern_visual=True)
        if VERSION in ("0.4.4", "0.4.5", "0.5.0", "0.5.1", "0.5.2"):
            state["association_prompt_seen"] = True
        if VERSION in ("0.5.0", "0.5.1", "0.5.2"):
            state.update(
                skin_layout="v-55 main v eq v playlist v library thinger", skin_keep_size=True
            )
        if VERSION == "0.5.2":
            # Make the explicit regular player choice distinguishable from fresh defaults.
            state.update(skin="", color_theme="")
        store.load()
        store.write(state)
        loaded = store.load()
        assert loaded == state and store.catalog_path.is_file()
        previous.write_text(json.dumps(loaded), encoding="utf-8")
        (root / "version").write_text(VERSION)
        print(f"Created a {VERSION} profile with duplicate queue rows and 5,000 named stations.")
        return

    from PyQt6.QtGui import QIcon, QImageReader
    from PyQt6.QtTest import QTest

    from linxamp import Window, application
    from playlist_folder import scan
    from skin import MODERN
    from smart import PRESETS
    from themes import MODERN_PRESETS

    if action == "fresh":
        assert not store.path.exists() and not store.backup.exists()
        app = application()
        window = Window()
        try:
            window.show()
            app.processEvents()
            assert window.s["skin"] == MODERN and window.desk.skin.artwork == MODERN
            assert window.s["color_theme"] == "Good Ol' Winamp"
            assert window.colors == MODERN_PRESETS["Good Ol' Winamp"]
            assert window.s["skin_scale"] == 0 and not window.s["skin_module_scales"]
            panel = window.desk.panels["main"]
            assert panel.isVisible() and panel.scale > 0 and not panel.grab().isNull()
        finally:
            window.shutdown()
        assert store.path.is_file()
        saved = store.load()
        assert not store.damaged and not store.recovered
        assert saved["skin"] == MODERN and saved["color_theme"] == "Good Ol' Winamp"
        assert saved["skin_scale"] == 0
        print(f"Installed {VERSION} opened Modern Silver with Good Ol' Winamp and automatic zoom.")
        return

    expected = json.loads(previous.read_bytes())
    baseline = (root / "version").read_text()
    loaded = store.load()
    assert not store.damaged and not store.recovered
    assert Path(expected["queue"][1]).samefile(DEMO)
    assert loaded["association_prompt_seen"] == expected.get("association_prompt_seen", False)
    for key, value in expected.items():
        assert loaded[key] == value, key
    for key in ("ratings", "statistics", "smart_views", "watched_folders"):
        assert loaded[key] == expected.get(key, {}), key
    assert not loaded["watch_startup"] and loaded["watch_minutes"] == 0
    assert loaded["entry_titles"] == {}
    assert not any(loaded[k] for k in ("request_q", "request_keep", "request_middle"))
    assert loaded["request_lists"] == {} and loaded["request_favorites"] == []
    assert loaded["startup_requests"] == ""
    fixture = root / "Playlists"
    fixture.mkdir()
    (fixture / "Encore.m3u8").write_text(source + "\n")
    assert scan(fixture, lambda: False) == ([(Path("Encore.m3u8"), [source], {})], 0)
    assert store.catalog_path.is_file()
    app = application()
    assert b"svg" in [bytes(name) for name in QImageReader.supportedImageFormats()]
    assert not QIcon(str(install / "linxamp.svg")).pixmap(32).isNull()
    assert not app.windowIcon().pixmap(32).isNull()
    window = Window()
    try:
        window.show()
        assert window.s["skin"] == "" and window.desk is None
        assert window.s["color_theme"] == "" and window.colors is None
        assert window.s["skin_scale"] == expected["skin_scale"]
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
        window.s["request_lists"]["Evening"] = window.requests.snapshot()
        window.s["request_favorites"] = ["Evening"]
        window.s["startup_requests"] = "Evening"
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
    # Only the deliberate edits above may differ from the input profile.
    expected.setdefault("ratings", {})[source] = 4
    expected.setdefault("smart_views", {})["Stars"] = PRESETS["Liked but overlooked"]
    expected["entry_titles"] = {"": {"2": [source, "Reprise"]}}
    expected["request_q"] = True
    expected["request_lists"] = {"Evening": [[source, 1, 2]]}
    expected["request_favorites"] = ["Evening"]
    expected["startup_requests"] = "Evening"
    for key, value in expected.items():
        assert saved[key] == value, key
    assert saved["ratings"] == {source: 4}
    assert saved["entry_titles"] == {"": {"2": [source, "Reprise"]}}
    assert saved["request_q"] and "requests" not in saved
    assert saved["request_lists"] == {"Evening": [[source, 1, 2]]}
    assert saved["request_favorites"] == ["Evening"]
    assert saved["startup_requests"] == "Evening"
    reopened = Window()
    try:
        assert reopened.desk is None and reopened.colors is None
        assert reopened.requests.pending == [2]
        assert reopened.engine.current is None and reopened.index == 1
    finally:
        reopened.shutdown()
    assert hashlib.sha256(song.read_bytes()).hexdigest() == (root / "song.sha256").read_text()
    print(f"Installed upgrade {baseline} to {VERSION} preserved settings and collections.")


if __name__ == "__main__":
    main()
