"""The app's backends by id: those read at build, and the lazy ones, made on first use (under a lock; a failed one again after a cool-down)."""

import logging
import threading
import time
from collections.abc import Callable, Iterator, Mapping

from dash_cockpit.core.backend import Backend, Lazy, as_backend

logger = logging.getLogger("dash_cockpit")

#: The seconds before a lookup tries a failed lazy backend again.
RETRY = 60.0


class Backends(Mapping):
    """A mapping of backends by id whose lazy entries are loaded on first lookup.

    A lookup of a lazy backend calls its ``load`` the first time (other threads
    wait). One that raises, or returns no backend of that id, is logged and missing
    (``get`` gives None, ``failure`` says why) until ``retry`` seconds have passed;
    the next lookup after that tries again. ``in``, iteration and ``pending`` load
    nothing.

    Parameters
    ----------
    ready
        The backends read at build, by id.
    lazy
        The lazy backends, by id.
    retry
        The seconds before a failed load is tried again.
    clock
        The time in seconds, for the cool-down.
    """

    def __init__(
        self,
        ready: Mapping[str, Backend],
        lazy: Mapping[str, Lazy],
        *,
        retry: float = RETRY,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ready = dict(ready)
        self._lazy = dict(lazy)
        self._failures: dict[str, str] = {}
        self._failed_at: dict[str, float] = {}
        self._retry = retry
        self._clock = clock
        self._locks = {key: threading.Lock() for key in self._lazy}

    def _waiting(self, key: str) -> bool:
        """Return whether a failed load is still in its cool-down."""
        failed = self._failed_at.get(key)
        return failed is not None and self._clock() - failed < self._retry

    def __getitem__(self, key: str) -> Backend:
        """Return the backend of ``key``, loaded on first use; KeyError if it is unknown or cannot be loaded."""
        if key in self._ready:
            return self._ready[key]
        if key not in self._lazy or self._waiting(key):
            raise KeyError(key)
        with self._locks[key]:
            if key not in self._ready and not self._waiting(key):
                self._load(key)
        if key not in self._ready:
            raise KeyError(key)
        return self._ready[key]

    def _load(self, key: str) -> None:
        lazy = self._lazy[key]
        try:
            backend = as_backend(lazy.load())
            if backend.id != key:
                raise ValueError(
                    f"load returned the backend {backend.id!r}, not {key!r}"
                )
        except Exception as error:
            logger.exception("backend %s could not be loaded", key)
            self._failures[key] = f"{type(error).__name__}: {error}"
            self._failed_at[key] = self._clock()
            return
        self._ready[key] = backend
        self._failures.pop(key, None)
        self._failed_at.pop(key, None)

    def __contains__(self, key: object) -> bool:
        """Return whether ``key`` names a backend, loaded or not."""
        return key in self._ready or key in self._lazy

    def __iter__(self) -> Iterator[str]:
        """Return an iterator over the backend ids: the loaded ones first, then the others."""
        return iter([*self._ready, *(k for k in self._lazy if k not in self._ready)])

    def __len__(self) -> int:
        """Return the number of backends, loaded or not."""
        return len(set(self._ready) | set(self._lazy))

    def pending(self, key: str) -> bool:
        """Return whether a backend is lazy and not loaded yet (nor failed)."""
        return (
            key in self._lazy and key not in self._ready and key not in self._failures
        )

    def title(self, key: str) -> str:
        """Return a backend's title without loading it: its own once loaded, else its lazy title or id."""
        if key in self._ready:
            return self._ready[key].title
        return (self._lazy[key].title if key in self._lazy else "") or key

    def failure(self, key: str) -> str | None:
        """Return why a lazy backend could not be loaded, or None."""
        return self._failures.get(key)

    def loaded(self) -> dict[str, Backend]:
        """Return every backend that can be loaded, loading the lazy ones."""
        return {
            key: backend for key in list(self) if (backend := self.get(key)) is not None
        }
