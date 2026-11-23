"""A tile whose run is still going in another request after the memo's wait gets a note, not an error."""

import threading
import time

from dash import Dash
from shell_helpers import Browser

from dash_cockpit.core.shared import Memo
from dash_cockpit.shell import app as shell_app
from dash_cockpit.shell import callbacks
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.options import options

RELEASE = threading.Event()


def _slow(values, context):
    RELEASE.wait(5)
    return [{"kind": "text", "data": "done"}]


BACKEND = {"id": "s", "title": "S", "views": {"v": {"label": "V", "run": _slow}}}


def test_a_tile_still_running_elsewhere_gets_a_note():
    found, _ = shell_app.load(BACKEND)
    start = {
        "v": 1,
        "nodes": [{"id": "s-1", "backend": "s", "view": "v", "values": {}}],
    }
    cockpit = Cockpit(
        found, start, options(start, title="T"), results=Memo(64, timeout=0.2)
    )
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.layout = shell_app.layout(cockpit.options, {})
    callbacks.register(app, cockpit)
    browser = Browser(app)
    resolved = browser.router(start, {"s-1": None})["s-1"]
    first = threading.Thread(target=lambda: browser.tile(start, "s-1", resolved))
    first.start()
    time.sleep(0.05)
    try:
        body = browser.tile(start, "s-1", resolved)
    finally:
        RELEASE.set()
        first.join(5)
    assert "Still running after 0.2 s" in str(body)
