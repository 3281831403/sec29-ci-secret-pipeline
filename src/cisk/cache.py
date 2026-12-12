"""Bounded store for answered row lists.

Keys are the four facts a caller asks with.  A stored list never leaves the store
by reference: ``fetch`` and ``keep`` both copy the row dictionaries, so a caller
that edits a returned answer cannot poison the next one.  The store is a pure
cache: eviction never changes the answer a miss would recompute.
"""

from __future__ import annotations

from collections import OrderedDict


def _copy_rows(rows):
    return [dict(row) for row in rows]


class Shelf:
    """A bounded LRU store for answered row lists."""

    def __init__(self, capacity=5):
        self.capacity = int(capacity)
        self._items = OrderedDict()
        self.hits = 0
        self.misses = 0

    def fetch(self, key):
        if key in self._items:
            self.hits += 1
            self._items.move_to_end(key)
            return _copy_rows(self._items[key])
        self.misses += 1
        return None

    def keep(self, key, rows):
        if self.capacity <= 0:
            return
        self._items[key] = _copy_rows(rows)
        self._items.move_to_end(key)
        while len(self._items) > self.capacity:
            self._items.popitem(last=False)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._items)}
