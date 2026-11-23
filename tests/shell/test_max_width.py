"""The page's content at most ``max_width`` pixels wide, centred; None: the full width."""

import json

import pytest
from shell_helpers import to_json

import dash_cockpit

BACKEND = {
    "id": "w",
    "title": "W",
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def _main_style(app) -> dict:
    found = []

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            if props.get("id") == "ck-main":
                found.append(props.get("style"))
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(json.loads(json.dumps(to_json(app.layout))))
    return found[0]


def test_max_width_centres_the_content():
    assert _main_style(dash_cockpit.build(BACKEND, title="T")) == {
        "maxWidth": "1600px",
        "marginLeft": "auto",
        "marginRight": "auto",
        "width": "100%",
    }
    assert (
        _main_style(dash_cockpit.build(BACKEND, title="T", max_width=900))["maxWidth"]
        == "900px"
    )
    assert _main_style(dash_cockpit.build(BACKEND, title="T", max_width=None)) == {}


@pytest.mark.parametrize("bad", [0, 100, True, "1600px", 12.5])
def test_max_width_is_checked(bad):
    with pytest.raises(ValueError, match="max_width"):
        dash_cockpit.build(BACKEND, title="T", max_width=bad)
