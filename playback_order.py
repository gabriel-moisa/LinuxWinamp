"""Playback navigation by queue position, independent of file identity or audio state."""

import random
from collections import Counter, deque


def saved_requests(entries):
    """Keep distinct, well-formed references without needing the original playlist."""
    if not isinstance(entries, list):
        return []
    seen = set()
    result = []
    for entry in entries:
        if not isinstance(entry, list) or len(entry) != 3:
            continue
        src, ordinal, count = entry
        if (
            not isinstance(src, str)
            or not src.strip()
            or "\0" in src
            or type(ordinal) is not int
            or type(count) is not int
            or not 0 <= ordinal < count
        ):
            continue
        try:
            src.encode("utf-8")
        except UnicodeError:
            continue
        key = (src, ordinal, count)
        if key not in seen:
            seen.add(key)
            result.append(entry.copy())
    return result


def request_entries(rows, indices):
    """Capture a selection in display order, identifying copies in source order."""
    selected = {i for i in indices if 0 <= i < len(rows)}
    if not selected:
        return []
    wanted = {rows[i] for i in selected}
    counts = Counter()
    ordinals = {}
    for i, src in enumerate(rows):
        if src in wanted:
            if i in selected:
                ordinals[i] = counts[src]
            counts[src] += 1
    return [[rows[i], ordinals[i], counts[rows[i]]] for i in indices if i in ordinals]


def _matches(rows, entries):
    if not entries:
        return {}
    matches = {src: [] for src, _, _ in entries}
    for i, src in enumerate(rows):
        if src in matches:
            matches[src].append(i)
    return matches


def _resolve(rows, entries):
    matches = _matches(rows, entries)
    return [matches[src][ordinal] for src, ordinal, count in entries if len(matches[src]) == count]


def match_selection(rows, entries):
    """For new requests, reuse available copies and mark extra rows for insertion."""
    matches = _matches(rows, entries)
    used = Counter()
    for src, ordinal, count in entries:
        copies = matches[src]
        if len(copies) != count:
            ordinal = used[src]
            used[src] += 1
        yield copies[ordinal] if ordinal < len(copies) else None


class PlaybackRequests:
    """One-off choices identified by their positions in the live playlist."""

    def __init__(self, queue):
        self.queue = queue
        self.pending = []
        self._numbers = {}
        self.reset()

    def reset(self):
        """Cancel the return point, preserving any choices still waiting."""
        self._resume = None
        self._played = set()

    def number(self, index):
        return self._numbers.get(index, 0)

    def _set(self, pending):
        if pending == self.pending:
            return False
        self.pending = pending
        self._numbers = {index: n for n, index in enumerate(pending, 1)}
        return True

    def _indices(self, indices):
        size = len(self.queue)
        return dict.fromkeys(i for i in indices if type(i) is int and 0 <= i < size)

    def set_pending(self, indices):
        """Replace only the waiting choices, leaving the current return point intact."""
        return self._set(list(self._indices(indices)))

    def toggle(self, indices):
        selected = self._indices(indices)
        keep = [i for i in self.pending if i not in selected]
        keep.extend(i for i in selected if i not in self._numbers)
        return self._set(keep)

    def remove(self, indices):
        removed = set(indices)
        return self._set([i for i in self.pending if i not in removed])

    def clear(self):
        return self._set([])

    def move(self, position, delta):
        dest = position + delta
        size = len(self.pending)
        if not (0 <= position < size and 0 <= dest < size):
            return False
        order = self.pending.copy()
        order.insert(dest, order.pop(position))
        return self._set(order)

    def remap(self, positions):
        """Keep the saved successor, falling through deleted rows in their old order."""
        if self._resume is not None:
            if self._resume in positions:
                self._resume = positions[self._resume]
            else:
                survivor = min((i for i in positions if i > self._resume), default=None)
                self._resume = positions.get(survivor, max(positions.values(), default=-1) + 1)
        self._played = {positions[i] for i in self._played if i in positions}
        return self._set([positions[i] for i in self.pending if i in positions])

    def snapshot(self):
        """Save pending order as [source, zero-based occurrence, total occurrences]."""
        return request_entries(self.queue, self.pending)

    def resolve(self, entries):
        """Preview live positions without guessing when a duplicate was added or removed."""
        return _resolve(self.queue, saved_requests(entries))

    def replace(self, old_rows, new_rows, keep):
        """Replace the live playlist and cancel any previous playback handoff."""
        self.reset()
        return self._set(
            _resolve(new_rows, request_entries(old_rows, self.pending)) if keep else []
        )

    def relink(self, saved_lists, old, new):
        """Readdress saved requests before the player replaces every old path in place."""
        if not saved_lists:
            return {}
        # A merge changes occurrence numbers for both sources, including in
        # lists which requested only the destination. Count them in live order.
        positions = {old: [], new: []}
        total = 0
        for src in self.queue:
            if src in positions:
                positions[src].append(total)
                total += 1
        result = {}
        for name, raw in saved_lists.items():
            entries = saved_requests(raw)
            saved = []
            merge = old != new and all(
                positions[path] or any(row[0] == path for row in entries) for path in positions
            )
            for src, ordinal, count in entries:
                if merge and src in positions:
                    if len(positions[src]) != count:
                        continue
                    saved.append([new, positions[src][ordinal], total])
                else:
                    saved.append([new if src == old else src, ordinal, count])
            if saved:
                result[name] = saved
        return result

    def interrupts(self, current):
        """Crossfade is only safe if advancing still means the adjacent track."""
        return bool(self.pending) or self._resume is not None or current + 1 in self._played

    def next(self, current, wrap, shuffle):
        size = len(self.queue)
        if self.pending:
            target = self.pending[0]
            self._set(self.pending[1:])
            if shuffle is not None:
                shuffle.request(current, size, target)
            else:
                if self._resume is None:
                    self._resume = current + 1
                self._played.add(target)
            return target
        if shuffle is not None:
            return shuffle.next(current, size, wrap)
        target = current + 1 if self._resume is None else self._resume
        self._resume = None
        # A requested row has already had its turn in this sequential pass.
        while target in self._played:
            self._played.remove(target)
            target += 1
        if target < size:
            return target
        self.reset()
        if wrap:
            return 1 if current == 0 and size > 1 else 0
        return None


class ShuffleOrder:
    """A permutation per pass, with a reversible history and explicit requests.

    Positions refer to occurrences, so two copies of a file are separate choices.
    The queue owner remaps positions when it moves, inserts or deletes rows.
    """

    def __init__(self, rng=None):
        self._random = rng if rng is not None else random.Random()
        self.reset()

    def reset(self):
        self._unheard = None
        self._back = deque(maxlen=500)
        self._forward = []
        self._priority = deque()

    def remap(self, positions):
        """Map surviving old positions to new ones, forgetting removed rows."""

        def translated(sequence):
            return [positions[i] for i in sequence if i in positions]

        self._back = deque(translated(self._back), maxlen=self._back.maxlen)
        self._forward = translated(self._forward)
        self._priority = deque(translated(self._priority))
        if self._unheard is not None:
            self._unheard = translated(self._unheard)

    def appended(self, start, count):
        """Include new tracks in the ongoing pass without replaying earlier ones."""
        if self._unheard is not None:
            self._unheard.extend(range(start, start + count))
            self._random.shuffle(self._unheard)

    def prioritize(self, indices):
        """The latest selection goes first. Do not also draw it from the random pool."""
        requested = list(dict.fromkeys(indices))
        chosen = set(requested)
        self._priority = deque(requested + [i for i in self._priority if i not in chosen])
        self._forward = [i for i in self._forward if i not in chosen]
        if self._unheard is not None:
            self._unheard = [i for i in self._unheard if i not in chosen]

    def previous(self, current):
        if not self._back:
            return current
        self._forward.append(current)
        return self._back.pop()

    def _prepare(self, current, size):
        if self._unheard is None:
            exclude = {current, *self._priority}
            self._unheard = [i for i in range(size) if i not in exclude]
            self._random.shuffle(self._unheard)

    def request(self, current, size, target):
        # Draw the normal permutation before removing the request so the
        # remaining choices keep their order even on the first transition.
        self._prepare(current, size)
        self.prioritize([target])
        self.next(current, size, wrap=False)
        # Reserve the next draw alongside navigation history. Appending
        # tracks may reshuffle the remaining pool while the request plays.
        if not self._priority and not self._forward and self._unheard:
            self._forward.append(self._unheard.pop())

    def next(self, current, size, wrap):
        self._prepare(current, size)
        if self._priority:
            target = self._priority.popleft()
        elif self._forward:
            target = self._forward.pop()
        else:
            if not self._unheard:
                if not wrap:
                    return None
                # A new pass includes every occurrence. Keep the last track of
                # the previous pass away from the first draw when possible.
                self._unheard = list(range(size))
                self._random.shuffle(self._unheard)
                if size > 1 and self._unheard[-1] == current:
                    other = self._random.randrange(size - 1)
                    self._unheard[-1], self._unheard[other] = self._unheard[other], current
            target = self._unheard.pop()
        self._back.append(current)
        return target
