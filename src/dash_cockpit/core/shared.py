"""A group's shared step: ``Group.prepare`` run once per group and values, its result kept in a bounded memo that threads share.

The tiles of a group run in parallel; the first to ask computes, the others wait for
its result. A prepare that raises is kept as a failure too, so it is logged once.
"""

import hashlib
import json
import threading
from collections import OrderedDict
from collections.abc import Callable, Hashable

#: How many results a memo keeps by default (the least recently used goes first).
SIZE = 32


def digest(data: object) -> str:
    """Return a short hash of JSON-plain data (keys sorted)."""
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()[:16]


class Memo:
    """Results by key, at most ``size`` of them, computed once per key even when threads ask at the same time.

    Parameters
    ----------
    size
        The most results kept; the least recently used is dropped first.
    """

    def __init__(self, size: int = SIZE) -> None:
        self.size = max(1, int(size))
        self._lock = threading.Lock()
        self._done: OrderedDict[Hashable, object] = OrderedDict()
        self._running: dict[Hashable, threading.Event] = {}

    def get(self, key: Hashable, compute: Callable[[], object]) -> object:
        """Return the result of ``key``: kept, else ``compute()`` (once; other threads asking meanwhile wait for it).

        ``compute`` should not raise; if it does, nothing is kept, the waiting threads
        compute again and the error is raised to the caller.
        """
        while True:
            with self._lock:
                if key in self._done:
                    self._done.move_to_end(key)
                    return self._done[key]
                event = self._running.get(key)
                owner = event is None
                if owner:
                    event = self._running[key] = threading.Event()
            if not owner:
                event.wait()
                continue  # kept now (or dropped again: then computed here)
            try:
                found = compute()
            except BaseException:
                with self._lock:
                    self._running.pop(key, None)
                event.set()
                raise
            with self._lock:
                self._done[key] = found
                self._done.move_to_end(key)
                while len(self._done) > self.size:
                    self._done.popitem(last=False)
                self._running.pop(key, None)
            event.set()
            return found

    def put(self, key: Hashable, value: object) -> None:
        """Keep ``value`` as the result of ``key``, over a kept one."""
        with self._lock:
            self._done[key] = value
            self._done.move_to_end(key)
            while len(self._done) > self.size:
                self._done.popitem(last=False)

    def __len__(self) -> int:
        """Return the number of kept results."""
        with self._lock:
            return len(self._done)

    def clear(self) -> None:
        """Drop every kept result."""
        with self._lock:
            self._done.clear()
