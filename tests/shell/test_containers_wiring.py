"""Container elements in the app: drawn by the kit through the renderers (project kinds too), their parts' events reach ``on_event``."""

import json

from shell_helpers import Browser, ids_in, pid, to_json

import dash_cockpit
from dash_cockpit import kit
from dash_cockpit.kit.renderers import render


def _chip(element, id_):
    return kit.button(
        id_, element["data"]["target"], "toggle", element["data"]["label"]
    )


def _run(values, context):
    chip = {
        "kind": "chip",
        "id": "on",
        "data": {"target": "x", "label": f"x is {values['x']}"},
    }
    figure = {"kind": "figure", "data": {"data": [], "layout": {}}}
    return [
        {
            "kind": "columns",
            "id": "cols",
            "widths": [2, 1],
            "data": [
                [{"kind": "text", "data": "left"}, figure],
                [
                    {
                        "kind": "stack",
                        "data": [[chip], [{"kind": "text", "data": "under"}]],
                    }
                ],
            ],
        }
    ]


def _event(values, event, context):
    if event["type"] == "element" and event["data"]["action"] == "toggle":
        return {"x": not values["x"]}
    return {}


BACKEND = {
    "id": "c",
    "title": "C",
    "views": {
        "v": {
            "label": "V",
            "run": _run,
            "controls": [{"key": "x", "label": "X", "kind": "switch"}],
            "on_event": _event,
        }
    },
}


def test_columns_draw_nested_elements_and_a_nested_part_emits():
    app = dash_cockpit.build(BACKEND, title="T", elements={"chip": _chip})
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    body = browser.tile(state, "c-1")
    text = json.dumps(body)
    assert (
        '"ck-columns"' in text
        and '"ck-stack"' in text
        and "minmax(0, 2fr) minmax(0, 1fr)" in text
    )
    assert "left" in text and "under" in text and "x is False" in text
    # nested ids: their own keys, a figure's role "el" (its events)
    assert [i["key"] for i in ids_in(body, "item")] == [
        "cols",
        "cols.0.0",
        "cols.1.0",
        "cols.1.0.1.0",
    ]
    figure = [i for i in ids_in(body, "el") if "on" not in i]
    assert [i["key"] for i in figure] == ["cols.0.1"]
    (part,) = [i for i in ids_in(body, "el") if i.get("on") == "click"]
    assert part["key"] == "on" and part["target"] == "x"
    found, rev, _ = browser.events(state, pid(part) + ".n_clicks", clicks=[(part, 1)])
    assert found["nodes"][0]["values"] == {"x": True} and rev == 1


def test_a_container_too_deep_or_broken_draws_a_note():
    element = {"kind": "text", "data": "deep"}
    for _ in range(6):
        element = {"kind": "stack", "data": [[element]]}
    assert "nested deeper" in json.dumps(to_json(render(element, "n", 0)))
    assert "could not be drawn" in json.dumps(
        to_json(render({"kind": "columns", "data": "x"}, "n", 0))
    )
