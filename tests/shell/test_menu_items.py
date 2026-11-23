"""A view's own menu items: a link, or an event of type "menu" for its on_event."""

import json

import pytest
from shell_helpers import Browser, applied, dispatch, ids_in, item, pid, to_json

import dash_cockpit
from dash_cockpit.core.backend import MenuItem, as_backend
from dash_cockpit.kit.ids import cid

RECEIVED: list[dict] = []


def _run(values, context):
    return [{"kind": "text", "data": str(values["n"])}]


def _on_event(values, event, context):
    RECEIVED.append(event)
    return {"n": 0} if event == {"type": "menu", "source": "zero", "data": None} else {}


MENU = [
    {"id": "zero", "label": "Set to zero"},
    MenuItem("docs", "Documentation", href="https://example.org/docs"),
]
BACKEND = {
    "id": "m",
    "title": "M",
    "groups": {
        "g": {
            "label": "G",
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 5}],
        }
    },
    "views": {"v": {"label": "V", "run": _run, "on_event": _on_event, "menu": MENU}},
}


def test_an_item_reaches_on_event_and_a_link_opens():
    RECEIVED.clear()
    app = dash_cockpit.build(BACKEND, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state)["ck-main"]["children"]
    (zero,) = ids_in(main, "custom")
    assert zero == cid("m-2", "custom", "zero")
    text = json.dumps(to_json(main))
    assert '"href": "https://example.org/docs"' in text and '"target": "_blank"' in text
    key = browser.by_input("custom")
    outputs = [item("ck-state", "data", out=True), item("ck-rev", "data", out=True)]
    response = dispatch(
        app,
        key,
        [[item(zero, "n_clicks", 1)]],
        [item("ck-state", "data", state), item("ck-rev", "data", 0)],
        outputs,
        [pid(zero) + ".n_clicks"],
    )
    assert RECEIVED == [{"type": "menu", "source": "zero", "data": None}]
    assert (
        applied(state, response["ck-state"]["data"])["nodes"][0]["values"] == {"n": 0}
        and response["ck-rev"]["data"] == 1
    )


@pytest.mark.parametrize(
    "menu",
    [
        "x",
        [{"id": "bad id", "label": "L"}],
        [{"id": "a", "label": ""}],
        [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}],
        [{"id": "a", "label": "A", "href": "javascript:x"}],
    ],
)
def test_menu_items_are_checked(menu):
    with pytest.raises(ValueError, match=r"menu|href"):
        as_backend(
            {**BACKEND, "views": {"v": {"label": "V", "run": _run, "menu": menu}}}
        )
