"""Binary horizontal and vertical splits for the classic player windows."""

import re

from PyQt6.QtCore import QPoint, QRect

from skin import MODERN_HEIGHT, MODERN_TITLE, MODERN_WIDTH, VIS_HEIGHT, modern_path

PANELS = ("main", "eq", "thinger", "playlist", "library")
STACK = "v v v v main eq thinger playlist library"
WIDE = "v h v v main eq thinger playlist library"
BENTO = "v v v main eq thinger h library playlist"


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


def relocate(node, source, target, edge, offset=0):
    """Remove a panel before splitting its new neighbour's slot."""
    if isinstance(node, str):
        if node == source:
            return None
        if node == target:
            pair = (source, target) if edge in ("left", "top") else (target, source)
            axis = "h" if edge in ("left", "right") else "v"
            if offset:
                axis += f"{-offset if edge in ('top', 'left') else offset:+d}"
            return (axis, *pair)
        return node
    axis, a, b = node
    return combine(
        axis, relocate(a, source, target, edge, offset), relocate(b, source, target, edge, offset)
    )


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
    gaps = []
    for first in left.values():
        for second in right.values():
            if axis == "v" and first.left() <= second.right() and second.left() <= first.right():
                gaps.append(first.bottom() + 1 - second.top())
            elif axis == "h" and first.top() <= second.bottom() and second.top() <= first.bottom():
                gaps.append(first.right() + 1 - second.left())
    # The only contact may be inside the far group's L-shaped recess.
    # In that case the near group must slide in to meet the far one.
    offset = max(gaps, default=0)
    for rect in (right if offset >= 0 else left).values():
        rect.translate(abs(offset) if axis == "h" else 0, abs(offset) if axis == "v" else 0)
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


def scaled_edges(points, factor):
    """Round shared coordinates once and preserve even a one-pixel contact."""
    points = sorted(set(points))
    last = round(points[-1] * factor)
    step = int(last >= len(points) - 1)
    previous = -step
    result = {}
    for i, point in enumerate(points):
        maximum = last - (len(points) - i - 1) * step
        previous = min(maximum, max(previous + step, round(point * factor)))
        result[point] = previous
    return result


def module_scale(settings, key, group):
    return settings.get("skin_module_scales", {}).get(key, 0) / 100 or group


def face_size(settings, key):
    """Native artwork dimensions. Only a detached Modern drawer needs a title."""
    if key == "thinger":
        return 275, 60
    if not modern_path(settings.get("skin")):
        return 275, 116
    width = settings.get("modern_width", MODERN_WIDTH)
    if key == "eq":
        if key in settings["skin_floating"]:
            return MODERN_WIDTH, 116 + MODERN_TITLE
        if key in settings.get("skin_module_scales", {}) or key in settings["skin_sizes"]:
            width = MODERN_WIDTH
        return width, 116
    if key == "main":
        extra = (
            settings.get("modern_vis_height", VIS_HEIGHT) if settings.get("modern_visual") else 0
        )
        return width, MODERN_HEIGHT + extra
    return MODERN_WIDTH, MODERN_HEIGHT


def minimum_viewport(key, z, settings):
    width, height = face_size(settings, key)
    if key == "library":
        return max(480, round(width * z)), max(260, round(100 * z))
    scaled_width = round(width * z)
    if key == "playlist" and modern_path(settings.get("skin")):
        # Match the player's rounded height. At 112% a one-pixel overlap
        # with a wider EQ would push the whole playlist past its right edge.
        return scaled_width, round(scaled_width * height / width)
    return scaled_width, round(height * z)


def fit(settings, screen=None, *, tool_screens=None):
    """Fit the attached group. Keep preferred sizes independent of the screen.

    Without a screen, return the requested geometry for docking and layout edits.
    A detached tool never inherits a temporary reduction of the attached group.
    """
    floating = settings["skin_floating"]
    attached = set(settings["skin_panels"]) - set(floating) | {"main"}
    shaded = settings["skin_shaded"]
    sizes = settings["skin_sizes"]
    free = settings.get("skin_free_sizes", {})
    independent = settings.get("skin_module_scales", {})
    wide = settings["skin_wide"]
    aligned = settings.get("skin_aligned")
    layout = "" if aligned else settings["skin_layout"]
    root = tree(layout, wide)
    requested = settings["skin_scale"] or 200
    maximum = requested / 100

    def limits(area):
        return max(1, area.width()), max(1, area.height() - 8)

    bounds = limits(screen) if screen is not None else None
    local = {
        key: limits(area)
        for key, area in (tool_screens or {}).items()
        if bounds and key in floating
    }
    modern = modern_path(settings.get("skin"))
    library_height = settings.get("modern_library_height", 400) if modern else 238
    widths = {}
    heights = {}
    for key in PANELS:
        widths[key], heights[key] = face_size(settings, key)
    heights["playlist"] += 29 * settings["skin_rows"]

    def compact(key):
        if not modern:
            return 14
        return 25 if key in ("main", "playlist") else MODERN_TITLE

    if not layout and wide and "playlist" in attached and "playlist" not in independent:
        heights["playlist"] = max(
            heights["playlist"],
            sum(
                compact(k) if k in shaded else heights[k]
                for k in ("main", "eq", "thinger")
                if k in attached
            ),
        )

    def dimensions(group_scale):
        result = {}
        for key in PANELS:
            z = module_scale(settings, key, group_scale)
            if key == "library":
                width, height = (
                    max(680, round(z * 2 * widths[key])),
                    max(290, round(z * library_height)),
                )
            else:
                width, height = round(z * widths[key]), round(z * heights[key])
            custom = free[key] if key in floating and key in free else sizes.get(key)
            if custom and not (modern and key == "main"):
                width, height = custom
                if (key in independent or modern) and key in ("playlist", "library"):
                    min_w, min_h = minimum_viewport(key, z, settings)
                    width, height = max(min_w, width), max(min_h, height)
            # Pre-clipping the player would let an oversized group pass
            # the fit test with a zoom larger than its actual artwork.
            limit = local.get(key, bounds)
            if key in attached and not custom and key not in independent:
                limit = None
            if limit:
                width, height = min(width, limit[0]), min(height, limit[1])
            if key in ("playlist", "library"):
                if key in shaded:
                    height = round(compact(key) * min(z, width / widths[key]))
            else:
                h = compact(key) if key in shaded else heights[key]
                if limit:
                    width = min(width, round(limit[1] * widths[key] / h))
                height = round(width * h / widths[key])
            result[key] = (max(1, width), max(1, height))
        return result

    def arrange(dims, z, extra=None):
        shown = {key: dims[key] for key in attached}
        if extra is not None:
            # Give up excess rows and columns before shrinking the artwork.
            # Only the temporary viewport changes. Stored dimensions stay intact.
            for key in ("playlist", "library"):
                if key in shown:
                    base = minimum_viewport(key, module_scale(settings, key, z), settings)
                    w, h = shown[key]
                    shown[key] = (min(w, base[0] + extra[0]), min(h, base[1] + extra[1]))
        if modern and layout == BENTO:
            # One player spans both lower panes. Fit the shared edges after
            # rounding, without overwriting the detached sizes or zoom.
            span = shown["main"][0]
            lower = [key for key in ("library", "playlist") if key in shown]
            if len(lower) == 1:
                key = lower[0]
                shown[key] = (span, shown[key][1])
            elif lower:
                editor = max(round(z * MODERN_WIDTH), shown["playlist"][0])
                editor = min(editor, max(span // 3, span - 480))
                height = max(shown[key][1] for key in lower)
                for key, width in zip(lower, (span - editor, editor), strict=True):
                    shown[key] = (width, shown[key][1] if key in shaded else height)
        if aligned:
            # Share the rounded edges, including at fractional scales.
            side = wide and "playlist" in attached
            width = shown["main"][0]
            span = width
            stack = 0
            for key in ("main", "eq", "thinger"):
                if key in attached:
                    if key not in independent and not (modern and key == "eq" and key in sizes):
                        h = max(
                            1,
                            round(
                                width
                                * (compact(key) if key in shaded else heights[key])
                                / widths[key]
                            ),
                        )
                        shown[key] = (width, h)
                    span = max(span, shown[key][0])
                    stack += shown[key][1]
            if "playlist" in attached:
                w, h = shown["playlist"]
                if "playlist" not in independent:
                    if not side:
                        w = span
                    elif "playlist" not in shaded:
                        h = max(MODERN_HEIGHT if modern else 116, stack)
                shown["playlist"] = (w, h)
                span = span + w if side else max(span, w)
            if "library" in attached and "library" not in independent:
                # A usable library can be wider than a 100% stack. Opening
                # it must not enlarge the player or the EQ.
                shown["library"] = (max(span, 480), shown["library"][1])
        return place(root, shown, z / maximum)

    def fits(rects):
        width, height = extent(rects)
        return width <= bounds[0] and height <= bounds[1]

    preferred = dimensions(maximum)
    group = arrange(preferred, maximum)
    if bounds is None or fits(group):
        return maximum, group, preferred

    # Find the largest percentage that admits the minimum viewports. This is
    # a screen constraint only, never the starting value for the next zoom.
    z = maximum
    dims = preferred
    extra = [0, 0]
    group = arrange(dims, z, extra)
    if not fits(group):
        low, high = 100, requested - 1
        z = 1
        dims = dimensions(z)
        group = arrange(dims, z, extra)
        if not fits(group):
            # Keep shared edges coincident even on a very small display.
            width, height = extent(group)
            factor = min(bounds[0] / width, bounds[1] / height)
            xs = scaled_edges((x for r in group.values() for x in (r.x(), r.right() + 1)), factor)
            ys = scaled_edges((y for r in group.values() for y in (r.y(), r.bottom() + 1)), factor)
            for rect in group.values():
                x, y = xs[rect.x()], ys[rect.y()]
                right, bottom = xs[rect.right() + 1], ys[rect.bottom() + 1]
                rect.setRect(x, y, max(1, right - x), max(1, bottom - y))
            return factor, group, preferred
        while low <= high:
            mid = (low + high) // 2
            candidate = dimensions(mid / 100)
            trial = arrange(candidate, mid / 100, extra)
            if fits(trial):
                z, dims, group = mid / 100, candidate, trial
                low = mid + 1
            else:
                high = mid - 1

    # Restore as much of each viewport as will fit. A split can stack several
    # panels or put them alongside one another, so check the composed bounds.
    for axis, limit in enumerate(bounds):
        extra[axis] = limit
        trial = arrange(dims, z, extra)
        if fits(trial):
            group = trial
            continue
        low, high = 0, limit
        while low + 1 < high:
            extra[axis] = (low + high) // 2
            trial = arrange(dims, z, extra)
            if fits(trial):
                low, group = extra[axis], trial
            else:
                high = extra[axis]
        extra[axis] = low
    return z, group, preferred


def snap_target(moving, pointer, panels, margin=18):
    """Match touching edges even when the mouse stays outside the target."""
    hits = []
    fallback = (None, None)
    for key, rect in panels.items():
        if rect.contains(pointer):
            fallback = key, drop_edge(pointer - rect.topLeft(), rect.size())
        if margin <= 0:
            continue
        overlap_x = min(moving.right(), rect.right()) - max(moving.left(), rect.left()) + 1
        overlap_y = min(moving.bottom(), rect.bottom()) - max(moving.top(), rect.top()) + 1
        if overlap_x >= min(28, rect.width(), moving.width()):
            for gap, edge in (
                (moving.top() - rect.bottom() - 1, "bottom"),
                (rect.top() - moving.bottom() - 1, "top"),
            ):
                if abs(gap) <= margin:
                    hits.append((abs(gap), abs(moving.left() - rect.left()), -overlap_x, key, edge))
        if overlap_y >= min(24, rect.height(), moving.height()) or (
            overlap_y > 0 and near_top(moving.top() - rect.top(), rect.height())
        ):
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


def near_top(delta, target_height):
    """Compare top edges before rounding, using the visible target height."""
    return 10 * abs(delta) <= target_height


def centered_left(edge, left, width, target_width):
    """Target-local left edge for a stack within 10% of the target's center."""
    if edge not in ("top", "bottom"):
        return None
    # Compare doubled centers before rounding, including at fractional zoom.
    if 5 * abs(2 * left + width - target_width) > target_width:
        return None
    return (target_width - width) // 2


def dock_alignment(edge, delta, size, target_size):
    """Return the corrected target-local offset along the touching edges."""
    if edge in ("left", "right"):
        return 0 if near_top(delta.y(), target_size.height()) else None
    return centered_left(edge, delta.x(), size.width(), target_size.width())


def seam(moving, edge, target, group, *, match=True, margin=18, center=True):
    """Return displacement and the shared edge segments for a physical snap."""
    horizontal = edge in ("left", "right")
    opposite = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}[edge]

    def border(rect, side):
        return getattr(rect, side)() + int(side in ("right", "bottom"))

    line = border(group[target], edge)
    if abs(line - border(moving, opposite)) > margin:
        return None, {}

    def span(rect):
        return (rect.top(), rect.bottom() + 1) if horizontal else (rect.left(), rect.right() + 1)

    start, end = span(moving)
    spans = {k: span(r) for k, r in group.items() if border(r, edge) == line}
    # Correct the span before finding contacts. A small overhang should not
    # stretch the playlist across the next panel in a row.
    rect = group[target]
    aligned = None
    if center:
        aligned = dock_alignment(
            edge, moving.topLeft() - rect.topLeft(), moving.size(), rect.size()
        )
        if aligned is not None:
            start = spans[target][0] + aligned
            end = start + (moving.height() if horizontal else moving.width())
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
        # An equal-length edge needs no stretching. Retain a deliberate
        # offset outside the centering zone instead of aligning it a second time.
        if last - first != end - start or (first, last) != spans[target]:
            start, end = first, last
    elif center and aligned is None and not horizontal:
        # Keep the existing tolerance for the corners of a vertical stack.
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
