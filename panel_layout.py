"""Binary horizontal and vertical splits for the classic player windows."""

import re

from PyQt6.QtCore import QPoint, QRect

PANELS = ("main", "eq", "thinger", "playlist", "library")
STACK = "v v v v main eq thinger playlist library"
WIDE = "v h v v main eq thinger playlist library"


def tree(layout, wide=False):
    """The saved prefix expression includes hidden and floating panels."""

    def read(tokens):
        key = next(tokens)
        return (
            (key, read(tokens), read(tokens)) if re.fullmatch(r"[hv](?:[+-]\d{1,5})?", key) else key
        )

    parts = layout.split()
    if len(parts) == 9 and all(parts.count(key) == 1 for key in PANELS):
        tokens = iter(parts)
        try:
            result = read(tokens)
            if not next(tokens, None):
                return result
        except StopIteration:
            pass
    return read(iter((WIDE if wide else STACK).split()))


def rescale_layout(layout, factor):
    def adjust(match):
        return f"{max(-99999, min(99999, round(int(match[0]) * factor))):+d}"

    return re.sub(r"(?<=[hv])[+-]\d+", adjust, layout)


def combine(axis, a, b):
    if not a or not b:
        return a or b
    return (axis, a, b)


def relocate(node, source, target, edge):
    """Remove a panel before splitting its new neighbour's slot."""
    if isinstance(node, str):
        if node == source:
            return None
        if node == target:
            pair = (source, target) if edge in ("left", "top") else (target, source)
            return ("h" if edge in ("left", "right") else "v", *pair)
        return node
    axis, a, b = node
    return combine(axis, relocate(a, source, target, edge), relocate(b, source, target, edge))


def alongside(node, source, edge, offset):
    """Attach to the outside of the existing stack without splitting any of its rows."""

    def remove(part):
        if isinstance(part, str):
            return None if part == source else part
        axis, a, b = part
        return combine(axis, remove(a), remove(b))

    group = remove(node)
    axis = "h" if edge in ("left", "right") else "v"
    if edge in ("left", "top"):
        return (axis + f"{-offset:+d}", source, group)
    return (axis + f"{offset:+d}", group, source)


def encode(node):
    if isinstance(node, str):
        return node
    axis, a, b = node
    return " ".join((axis, encode(a), encode(b)))


def place(node, sizes, scale=1):
    if isinstance(node, str):
        return {node: QRect(0, 0, *sizes[node])} if node in sizes else {}
    axis, a, b = node
    left = place(a, sizes, scale)
    right = place(b, sizes, scale)
    if not left or not right:
        return left or right
    if len(axis) > 1:
        # The signed displacement is perpendicular to the shared edge.
        cross = 1 if axis[0] == "h" else 0
        delta = round(int(axis[1:]) * scale)
        delta = max(1 - extent(right)[cross], min(extent(left)[cross] - 1, delta))
        for rect in (left if delta < 0 else right).values():
            rect.translate(0 if cross else abs(delta), abs(delta) if cross else 0)
        axis = axis[0]
    # Slide the two groups together until their actual edges touch.
    # A tall playlist to the right of the player must not push the EQ down.
    offset = 0
    for first in left.values():
        for second in right.values():
            if axis == "v" and first.left() <= second.right() and second.left() <= first.right():
                offset = max(offset, first.bottom() + 1 - second.top())
            elif axis == "h" and first.top() <= second.bottom() and second.top() <= first.bottom():
                offset = max(offset, first.right() + 1 - second.left())
    for rect in right.values():
        rect.translate(offset if axis == "h" else 0, offset if axis == "v" else 0)
    return left | right


def extent(rects):
    return (
        max((r.right() + 1 for r in rects.values()), default=0),
        max((r.bottom() + 1 for r in rects.values()), default=0),
    )


def tool_position(host, size, area, occupied, *, side_first):
    """Keep dialogs and floating tools on screen and clear of the active panels."""
    width, height = size.width(), size.height()
    right, bottom = area.right() + 1 - width, area.bottom() + 1 - height

    def bounded(x, y):
        return QPoint(max(area.left(), min(x, right)), max(area.top(), min(y, bottom)))

    def overlap(point):
        rect = QRect(point, size)
        parts = (rect.intersected(other) for other in occupied)
        return sum(r.width() * r.height() for r in parts if not r.isEmpty())

    below = (host.left(), host.bottom() + 9)
    beside = (host.right() + 9, host.top())
    for x, y in (
        *((beside, below) if side_first else (below, beside)),
        (host.left() - width - 8, host.top()),
        (host.left(), host.top() - height - 8),
    ):
        point = bounded(x, y)
        if not overlap(point):
            return point

    # A detached library or an open dialog can block the four usual spots.
    # Try a smaller gap before covering another panel on a narrow screen.
    for gap in (8, 0):
        xs = {host.left(), area.left(), right}
        ys = {host.top(), area.top(), bottom}
        for rect in occupied:
            xs.update((rect.left() - width - gap, rect.right() + 1 + gap))
            ys.update((rect.top() - height - gap, rect.bottom() + 1 + gap))
        best = min(
            (bounded(x, y) for x in sorted(xs) for y in sorted(ys)),
            key=lambda p: (overlap(p), (p - host.topLeft()).manhattanLength()),
        )
        if not overlap(best):
            return best
    return best


def fit(settings, screen):
    attached = set(settings["skin_panels"]) - set(settings["skin_floating"]) | {"main"}
    shaded = settings["skin_shaded"]
    sizes = settings["skin_sizes"]
    wide = settings["skin_wide"]
    layout = "" if settings.get("skin_aligned") else settings["skin_layout"]
    root = tree(layout, wide)
    maximum = settings["skin_scale"] / 100 or 2
    limit_w, limit_h = screen.width(), screen.height() - 8

    def dimensions(z):
        heights = {
            "main": 116,
            "eq": 116,
            "thinger": 60,
            "playlist": 116 + 29 * settings["skin_rows"],
        }
        if not layout and wide and "playlist" in attached:
            heights["playlist"] = max(
                heights["playlist"],
                sum(
                    14 if k in shaded else heights[k]
                    for k in ("main", "eq", "thinger")
                    if k in attached
                ),
            )
        result = {}
        for key in PANELS:
            if key == "library":
                width, height = max(680, round(z * 550)), max(290, round(z * 238))
            else:
                width, height = round(z * 275), round(z * heights[key])
            if key in sizes:
                width, height = sizes[key]
            if key in shaded:
                height = round(
                    14
                    * (width / 275 if key not in ("playlist", "library") else min(z, width / 275))
                )
            if key not in ("playlist", "library"):
                width = min(width, limit_w, round(limit_h * 275 / heights[key]))
                height = round(width * (14 if key in shaded else heights[key]) / 275)
            result[key] = (min(width, limit_w), min(height, limit_h))
        if settings.get("skin_aligned") and not layout:
            # Work from displayed integer sizes. Rounding just the total leaves
            # one-pixel seams at fractional zoom. Keep free sizes for later.
            side = wide and "playlist" in attached
            span = result["main"][0]
            if "library" in attached and not side:
                span = min(limit_w, max(span, 480))
            stack = 0
            for key in ("main", "eq", "thinger"):
                if key in attached:
                    h = round(span * (14 if key in shaded else heights[key]) / 275)
                    result[key] = (span, h)
                    stack += h
            if "playlist" in attached:
                w, h = result["playlist"]
                if side:
                    span += w
                    if "playlist" not in shaded:
                        h = max(116, stack)
                else:
                    w = span
                result["playlist"] = (w, h)
            if "library" in attached:
                result["library"] = (span, result["library"][1])
        return result

    # Try the preferred scale first. Only the default sizes shrink when
    # a group exceeds the available area. A user-resized panel keeps its size.
    z = maximum
    while True:
        dims = dimensions(z)
        group = place(root, {key: dims[key] for key in attached}, z / maximum)
        width, height = extent(group)
        if width <= limit_w and height <= limit_h:
            break
        if z <= 1:
            # Scale shared edges only once. Rounding each panel's size
            # independently can leave a seam or make a row overlap a neighbour
            # and move the EQ to the bottom of a tall playlist.
            factor = min(limit_w / width, limit_h / height)
            for rect in group.values():
                x, y = round(rect.x() * factor), round(rect.y() * factor)
                right, bottom = (
                    round((rect.right() + 1) * factor),
                    round((rect.bottom() + 1) * factor),
                )
                rect.setRect(x, y, max(1, right - x), max(1, bottom - y))
            break
        z = max(1, min(z - 0.01, int(z * min(limit_w / width, limit_h / height) * 100) / 100))
    return z, group, dims


def snap_target(moving, pointer, panels, margin=18):
    """Match touching edges even when the mouse stays outside the target."""
    hits = []
    fallback = (None, None)
    for key, rect in panels.items():
        if rect.contains(pointer):
            fallback = key, drop_edge(pointer - rect.topLeft(), rect.size())
        overlap_x = min(moving.right(), rect.right()) - max(moving.left(), rect.left()) + 1
        overlap_y = min(moving.bottom(), rect.bottom()) - max(moving.top(), rect.top()) + 1
        if overlap_x >= min(28, rect.width(), moving.width()):
            for gap, edge in (
                (moving.top() - rect.bottom() - 1, "bottom"),
                (rect.top() - moving.bottom() - 1, "top"),
            ):
                if abs(gap) <= margin:
                    hits.append((abs(gap), abs(moving.left() - rect.left()), -overlap_x, key, edge))
        if overlap_y >= min(24, rect.height(), moving.height()):
            for gap, edge in (
                (moving.left() - rect.right() - 1, "right"),
                (rect.left() - moving.right() - 1, "left"),
            ):
                if abs(gap) <= margin:
                    hits.append((abs(gap), abs(moving.top() - rect.top()), -overlap_y, key, edge))
    if fallback[0] is not None:
        # A deliberate drop on one panel takes priority over an incidental
        # edge near its neighbour.
        hits = [hit for hit in hits if hit[-2] == fallback[0]]
    if hits:
        return min(hits, key=lambda hit: hit[:3])[-2:]
    return fallback


def seam(moving, edge, target, group, *, match=True):
    """Return displacement and the shared edge segments for a physical snap."""
    horizontal = edge in ("left", "right")
    opposite = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}[edge]

    def border(rect, side):
        return getattr(rect, side)() + int(side in ("right", "bottom"))

    line = border(group[target], edge)
    if abs(line - border(moving, opposite)) > 18:
        return None, {}

    def span(rect):
        return (rect.top(), rect.bottom() + 1) if horizontal else (rect.left(), rect.right() + 1)

    start, end = span(moving)
    spans = {k: span(r) for k, r in group.items() if border(r, edge) == line}
    if match:
        # Extend only over contiguous panels touching the dragged edge.
        # Grazing the corner of the following panel shouldn't include it.
        first, last = spans[target]
        candidates = sorted(
            (a, b)
            for a, b in spans.values()
            if min(end, b) - max(start, a) >= min(24 if horizontal else 28, b - a, end - start)
        )
        for a, b in reversed(candidates):
            if b == first:
                first = a
        for a, b in candidates:
            if a == last:
                last = b
        start, end = first, last
    else:
        # A few pixels of tolerance for aligning tops, bottoms and corners.
        shift = min((v for a, b in spans.values() for v in (a - start, b - end)), key=abs)
        if abs(shift) <= 6:
            start += shift
            end += shift
    contacts = {
        k: (max(start, a) - a, min(end, b) - a)
        for k, (a, b) in spans.items()
        if start < b and end > a
    }
    if not contacts:
        return None, {}
    return start - min(span(r)[0] for r in group.values()), contacts


def drop_edge(pos, size):
    x = pos.x() / size.width()
    y = pos.y() / size.height()
    if x < 0.25:
        return "left"
    if x > 0.75:
        return "right"
    return "top" if y < 0.35 else "bottom"
