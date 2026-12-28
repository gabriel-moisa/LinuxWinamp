"""Binary horizontal and vertical splits for the classic player windows."""

from PyQt6.QtCore import QRect

PANELS = ("main", "eq", "thinger", "playlist", "library")
STACK = "v v v v main eq thinger playlist library"
WIDE = "v h v v main eq thinger playlist library"


def tree(layout, wide=False):
    """The saved prefix expression includes hidden and floating panels."""

    def read(tokens):
        key = next(tokens)
        return (key, read(tokens), read(tokens)) if key in ("h", "v") else key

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


def encode(node):
    if isinstance(node, str):
        return node
    axis, a, b = node
    return " ".join((axis, encode(a), encode(b)))


def place(node, sizes):
    if isinstance(node, str):
        return {node: QRect(0, 0, *sizes[node])} if node in sizes else {}
    axis, a, b = node
    left = place(a, sizes)
    right = place(b, sizes)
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


def fit(settings, screen):
    attached = set(settings["skin_panels"]) - set(settings["skin_floating"]) | {"main"}
    shaded = settings["skin_shaded"]
    sizes = settings["skin_sizes"]
    wide = settings["skin_wide"]
    layout = settings["skin_layout"]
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
        return result

    # Try the preferred scale first. Only the default sizes shrink when
    # a group exceeds the available area. A user-resized panel keeps its size.
    z = maximum
    while True:
        dims = dimensions(z)
        group = place(root, {key: dims[key] for key in attached})
        width, height = extent(group)
        if width <= limit_w and height <= limit_h:
            break
        if z <= 1:
            factor = min(limit_w / width, limit_h / height)
            group = place(
                root,
                {
                    key: (max(1, int(dims[key][0] * factor)), max(1, int(dims[key][1] * factor)))
                    for key in attached
                },
            )
            break
        z = max(1, min(z - 0.01, int(z * min(limit_w / width, limit_h / height) * 100) / 100))
    return z, group, dims


def snap_target(moving, pointer, panels, margin=18):
    """Match touching edges even when the mouse stays outside the target."""
    hits = []
    for key, rect in panels.items():
        if rect.contains(pointer):
            return key, drop_edge(pointer - rect.topLeft(), rect.size())
        overlap_x = min(moving.right(), rect.right()) - max(moving.left(), rect.left()) + 1
        overlap_y = min(moving.bottom(), rect.bottom()) - max(moving.top(), rect.top()) + 1
        if overlap_x >= min(28, rect.width(), moving.width()):
            for gap, edge in (
                (moving.top() - rect.bottom() - 1, "bottom"),
                (rect.top() - moving.bottom() - 1, "top"),
            ):
                if abs(gap) <= margin:
                    hits.append((abs(gap), -overlap_x, key, edge))
        if overlap_y >= min(24, rect.height(), moving.height()):
            for gap, edge in (
                (moving.left() - rect.right() - 1, "right"),
                (rect.left() - moving.right() - 1, "left"),
            ):
                if abs(gap) <= margin:
                    hits.append((abs(gap), -overlap_y, key, edge))
    if hits:
        return min(hits)[2:]
    return None, None


def drop_edge(pos, size):
    x = pos.x() / size.width()
    y = pos.y() / size.height()
    if x < 0.25:
        return "left"
    if x > 0.75:
        return "right"
    return "top" if y < 0.35 else "bottom"
