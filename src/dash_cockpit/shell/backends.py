"""The app's backends by id: those read at build, and the lazy ones, made on first use (once, under a lock)."""

import logging
import threading
from collections.abc import Iterator, Mapping

from dash_cockpit.core.backend import Backend, Lazy, as_backend

logger = logging.getLogger("dash_cockpit")


class Backends(Mapping):
    """A mapping of backends by id whose lazy entries are loaded on first lookup.

    A lookup of a lazy backend calls its ``load`` once, the first time (other threads
    wait); one that raises, or returns no backend of that id, is logged and missing
    from then on (``get`` gives None, ``failure`` says why). ``in``, iteration and
    ``pending`` load nothing.
    """

    def __init__(self, ready: Mapping[str, Backend], lazy: Mapping[str, Lazy]) -> None:
        self._ready = dict(ready)
        self._lazy = dict(lazy)
        self._failures: dict[str, str] = {}
        self._locks = {key: threading.Lock() for key in self._lazy}

    def __getitem__(self, key: str) -> Backend:
        """Return the backend of ``key``, loaded on first use; KeyError if it is unknown or cannot be loaded."""
        if key in self._ready:
            return self._ready[key]
        if key not in self._lazy or key in self._failures:
            raise KeyError(key)
        with self._locks[key]:
            if key not in self._ready and key not in self._failures:
                self._load(key)
        if key in self._failures:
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
            return
        self._ready[key] = backend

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
