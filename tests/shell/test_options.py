"""The app's options: read and checked once into a frozen ``Options``, which ``layout`` takes, and ``register`` in the cockpit's context."""

import dataclasses

import pytest
from dash import Dash
from shell_helpers import key_of

from dash_cockpit import grid
from dash_cockpit.core.state import start_state
from dash_cockpit.shell import app as shell_app
from dash_cockpit.shell import callbacks
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.options import Options, options

BACKEND = {
    "id": "b",
    "title": "B",
    "groups": {"g": {"label": "G"}},
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def _start() -> dict:
    found, _ = shell_app.load(BACKEND)
    return start_state(found.loaded())


def test_options_are_frozen_and_read_only():
    found = options(
        _start(), title="T", regions={"b-1": "left"}, grid=grid.plugin(["b-1"])
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        found.title = "U"
    with pytest.raises(TypeError):
        found.regions["b-1"] = "right"
    assert found.in_grid("b-1") is found.grid and found.in_grid("b-2") is None
    assert dict(found.regions) == {"b-1": "left"}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_width": 100},
        {"max_width": True},
        {"page_links": "footer"},
        {"grid": ["b-1"]},
        {"report": object()},
        {"regions": {"nope": "left"}},
        {"regions": {"b-1": "middle"}},
        {"collapsed": ["top"]},
        {"collapsed": "bottom"},
        {"presets": object()},
        {"elements": {"kind": "not a function"}},
        {
            "pages": [
                {"id": "p", "label": "P", "template": ["a"], "place": {"b-9": "a"}}
            ]
        },
    ],
)
def test_options_refuse_what_build_refuses(kwargs):
    with pytest.raises(ValueError):
        options(_start(), title="T", **kwargs)
    with pytest.raises(ValueError):
        shell_app.build(BACKEND, title="T", **kwargs)


def test_layout_and_register_take_the_options():
    start = _start()
    found = options(start, title="Options", page_links="sidebar")
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.layout = shell_app.layout(found, {})
    backends = {"b": shell_app.load(BACKEND)[0]["b"]}
    callbacks.register(app, Cockpit(backends, start, found))
    assert "Options" in str(app.layout) and key_of(app, "ck-main.children")
    assert isinstance(found, Options) and found.plugins == ()
