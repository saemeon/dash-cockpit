"""Fixtures shared by the report tests."""

import pytest

KALEIDO_TRIES = 3


@pytest.fixture
def kaleido_retry(monkeypatch):
    """Draw each figure again when kaleido fails, at most ``KALEIDO_TRIES`` times.

    kaleido sometimes fails on a figure ("kaleido_scopes is not defined", about one
    run in five), as its browser tab is not ready; a second try draws it.
    """
    figures = pytest.importorskip("dash_reportbuilder.figures")
    to_png = figures.to_png

    def retried(*args, **kwargs):
        for _ in range(KALEIDO_TRIES):
            png, reason = to_png(*args, **kwargs)
            if png is not None or not reason.startswith("kaleido failed"):
                break
        return png, reason

    monkeypatch.setattr(figures, "to_png", retried)
