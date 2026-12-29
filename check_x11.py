"""Native input checks for the private Xvfb session in test-xfce.sh."""

import shutil
import subprocess

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtTest import QTest

from test_linuxwinamp import wait_for


def pointer(*args):
    subprocess.run(["xdotool", *map(str, args)], check=True, timeout=3)
    QTest.qWait(95)


def move(point):
    pointer("mousemove", point.x(), point.y())


def box(widget):
    return QRect(widget.mapToGlobal(QPoint()), widget.size())


def click(panel, name):
    move(panel.mapToGlobal(panel.controls[name][0].center() * panel.scale))
    pointer("click", 1)


def check_on_top(w, tools):
    def above(handle):
        states = subprocess.check_output(
            ["xprop", "-id", str(int(handle.winId())), "_NET_WM_STATE"], text=True, timeout=3
        )
        return "_NET_WM_STATE_ABOVE" in states

    for enabled in (True, False):
        group = [w, *tools]
        geometry = [(int(v.winId()), box(v)) for v in group]
        w.toggle_on_top()
        QTest.qWait(100)
        assert geometry == [(int(v.winId()), box(v)) for v in group]
        for window in group:
            handle = window.windowHandle()
            assert int(window.winId()) == int(handle.winId())
            assert bool(handle.flags() & Qt.WindowType.WindowStaysOnTopHint) == enabled
            if shutil.which("xprop"):
                wait_for(lambda h=handle, target=enabled: above(h) == target)
    if not shutil.which("xprop"):
        print("X11 window flags checked. Install xprop for the window manager check.")


def check_classic(w, skin):
    w.s.update(
        skin_scale=125,
        skin_smooth=True,
        skin_panels=["eq", "playlist"],
        skin_floating=[],
        skin_layout="v+0 h+0 v v main thinger library playlist eq",
        skin_sizes={"playlist": [455, 550]},
    )
    w.set_skin(skin, startup=True)
    w.move(185, 114)
    w.activateWindow()
    d = w.desk
    main, eq, editor = (d.panels[k] for k in ("main", "eq", "playlist"))
    grip = QPoint(77, 8)

    def grab():
        origin = editor.mapToGlobal(grip)
        move(origin)
        pointer("mousedown", 1)
        move(origin + QPoint(42, 8))
        assert editor.isWindow() and d.moving is editor
        assert (editor.width(), editor.height()) == (455, 550)

    def drop(point, modifier=None):
        if modifier:
            pointer("keydown", modifier)
        try:
            move(point + grip)
            pointer("mouseup", 1)
        finally:
            if modifier:
                pointer("keyup", modifier)

    def cancel():
        pointer("key", "Escape")
        pointer("mouseup", 1)
        assert not d.moving and not main.drop_target and not eq.drop_target

    QTest.qWait(270)
    initial = [box(v) for v in (main, eq, editor)]
    assert main.width() == 344 and box(editor).left() == box(main).right() + 1
    edge = box(main).topRight() + QPoint(1, 0)
    grab()
    move(edge + QPoint(7, 1) + grip)
    assert main.drop_target == eq.drop_target == "right"
    assert w.s["skin_floating"] == []
    cancel()
    assert initial == [box(v) for v in (main, eq, editor)]

    grab()
    origin = QPoint(916, 130)
    drop(origin)
    assert box(editor).topLeft() == origin
    assert round(editor.scale * 100) == 125
    grab()
    move(edge + grip)
    cancel()
    assert box(editor).topLeft() == origin

    grab()
    drop(edge + QPoint(7, 1))
    assert not editor.isWindow() and editor.height() == main.height() + eq.height()
    assert box(editor).left() == edge.x()
    assert w.s["skin_scale"] == 125 and round(main.scale * 100) == 125
    d.detach("playlist")
    QTest.qWait(140)
    assert box(editor).topLeft() == origin and editor.height() == 550
    click(editor, "Dock")
    assert not editor.isWindow()

    grab()
    drop(edge + QPoint(5, 22), "ctrl")
    assert not editor.isWindow() and editor.height() == 550
    assert box(editor).top() - edge.y() == 22
    grab()
    drop(edge + QPoint(3, 8), "shift")
    assert editor.isWindow()
    d.set_scale("playlist", 125)
    d.set_scale("eq", 167)
    d.set_scale("main", 150)
    assert round(editor.scale * 100) == 125 and round(eq.scale * 100) == 167
    d.dock()
    QTest.qWait(160)
    assert not editor.isWindow()
    assert round(editor.scale * 100) == 125 and round(eq.scale * 100) == 167

    d.set_scale("main", 100)
    d.set_scale("eq", 0)
    d.set_scale("playlist", 0)
    click(main, "Library")
    library = d.panels["library"]
    assert library.isVisible()
    click(library, "Compact mode")
    assert library.shaded
    click(library, "Restore")
    assert not library.shaded
    d.toggle("library")
    d.set_scale("main", 125)
    d.set_scale("eq", 167)
    d.set_scale("playlist", 125)

    # Hold Shift through the reversal. The moving end of a selection
    # crosses its anchor while the same queue item keeps playing.
    queue = w.queue.copy()
    w.queue.extend([queue[0]] * 48)
    editor.update()
    QTest.qWait(120)
    move(editor.mapToGlobal(QPoint(54, 42) * editor.scale))
    pointer("click", 1)
    pointer("keydown", "Shift_L")
    try:
        pointer("key", "--repeat", 35, "--delay", 4, "Down")
        assert list(editor.selection) == list(range(1, 37))
        assert editor.top > 0
        pointer("key", "--repeat", 36, "--delay", 4, "Up")
        assert list(editor.selection) == [0, 1] and editor.top == 0
    finally:
        pointer("keyup", "Shift_L")
        w.queue[:] = queue
        editor.select([])
    print("Classic mouse docking, Escape, Shift, Ctrl, zoom, position and title controls passed")
