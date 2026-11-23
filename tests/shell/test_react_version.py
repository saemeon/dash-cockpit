"""Guard of the private Dash API that sets React 19 (``dash._dash_renderer._set_react_version``).

dash-mantine-components 3 needs React 19; Dash offers no public way to set it after import.
Check these tests on each Dash upgrade.
"""

import re

from dash import _dash_renderer

import dash_cockpit

BACKEND = {
    "id": "r",
    "title": "R",
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def test_private_api_exists():
    assert callable(getattr(_dash_renderer, "_set_react_version", None)), (
        "dash._dash_renderer._set_react_version is gone"
    )


def test_built_app_serves_react_19():
    app = dash_cockpit.build(BACKEND, title="T")
    page = app.server.test_client().get("/").get_data(as_text=True)
    react = set(re.findall(r"react@(\d+)\.", page))
    react_dom = set(re.findall(r"react-dom@(\d+)\.", page))
    assert react == {"19"}, f"React versions served: {react}"
    assert react_dom == {"19"}, f"React DOM versions served: {react_dom}"
