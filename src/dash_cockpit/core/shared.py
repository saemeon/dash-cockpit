"""A group's shared step: ``Group.prepare`` run once per group and values, its result kept in a bounded memo that threads share.

The tiles of a group run in parallel; the first to ask computes, the others wait for
its result, at most ``WAIT`` seconds. A failed prepare is handed to the tiles waiting
for it, so it is logged once, but not kept: the next run prepares again.
"""

import hashlib
import json
import threading
from collections import OrderedDict
from collections.abc import Callable, Hashable

#: How many results a memo keeps by default (the least recently used goes first).
SIZE = 32
#: How long a thread waits by default for another's computation of the same key, in
#: seconds.
WAIT = 120.0


def digest(data: object) -> str:
    """Return a short hash of JSON-plain data (keys sorted)."""
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()[:16]


class _Running:
    """A computation in progress: its owner sets ``done`` and, if it returned, ``result``."""

    def __init__(self) -> None:
        self.done = threading.Event()
        self.returned = False
        self.result: object = None


class Memo:
    """Results by key, at most ``size`` of them, computed once per key even when threads ask at the same time.

    Parameters
    ----------
    size
        The most results kept; the least recently used is dropped first.
    timeout
        The longest a thread waits for another's computation of the same key, in
        seconds; None: no limit.
    """

    def __init__(self, size: int = SIZE, timeout: float | None = WAIT) -> None:
        self.size = max(1, int(size))
        self.timeout = timeout
        self._lock = threading.Lock()
        self._done: OrderedDict[Hashable, object] = OrderedDict()
        self._running: dict[Hashable, _Running] = {}

    def get(
        self,
        key: Hashable,
        compute: Callable[[], object],
        *,
        keep: Callable[[object], bool] | None = None,
    ) -> object:
        """Return the result of ``key``: kept, else ``compute()`` (once; other threads asking meanwhile wait for it).

        ``compute`` should not raise; if it does, nothing is kept, the waiting threads
        compute again and the error is raised to the caller.

        Parameters
        ----------
        key
            The key of the result.
        compute
            The function that computes it.
        keep
            Whether a result is kept (a failure is not, so the next ask computes
            again); the threads waiting meanwhile get it all the same. None: every
            result is kept.

        Raises
        ------
        TimeoutError
            When another thread's computation of the same key takes longer than
            ``timeout``.
        """
        while True:
            with self._lock:
                if key in self._done:
                    self._done.move_to_end(key)
                    return self._done[key]
                running = self._running.get(key)
                owner = running is None
                if owner:
                    running = self._running[key] = _Running()
            if not owner:
                if not running.done.wait(self.timeout):
                    raise TimeoutError(f"still computing after {self.timeout} s")
                if running.returned:
                    return running.result
                continue  # the owner raised: computed here
            try:
                found = compute()
            except BaseException:
                with self._lock:
                    self._running.pop(key, None)
                running.done.set()
                raise
            with self._lock:
                if keep is None or keep(found):
                    self._done[key] = found
                    self._done.move_to_end(key)
                    while len(self._done) > self.size:
                        self._done.popitem(last=False)
                self._running.pop(key, None)
            running.result, running.returned = found, True
            running.done.set()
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
