"""Playback navigation by queue position, independent of file identity or audio state."""

import random
from collections import deque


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

    def next(self, current, size, wrap):
        if self._unheard is None:
            exclude = {current, *self._priority}
            self._unheard = [i for i in range(size) if i not in exclude]
            self._random.shuffle(self._unheard)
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
