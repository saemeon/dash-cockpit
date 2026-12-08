"""Events of a project's element parts, figure zooms (opt-in), and a held slider, through Dash's update endpoint."""

import json

from dash import dcc, html
from shell_helpers import Browser, ids_in, pid, to_json

import dash_cockpit
from dash_cockpit.kit import button, slider
from dash_cockpit.kit.ids import cid

RECEIVED: list[dict] = []


def _rows(element: dict, id_: dict) -> object:
    data = element["data"]
    parts = [
        slider(
            id_, "a", data["x"], 0, 10, 1, updatemode=data.get("updatemode", "mouseup")
        ),
        button(id_, "a", "unlock" if data["locked"] else "lock", "lock"),
    ]
    return html.Div(parts, id=id_)


def _run(values: dict, context: dict) -> list:
    rows = {
        "kind": "rows",
        "id": "rows",
        "data": {
            "x": values["x"],
            "locked": values["locked"],
            "updatemode": values["mode"],
        },
        "table": {"columns": ["x"], "rows": [[values["x"]]]},
    }
    figure = {"kind": "figure", "id": "fig", "data": {"data": [], "layout": {}}}
    return [rows, figure]


def _on_event(values: dict, event: dict, context: dict) -> dict:
    RECEIVED.append(event)
    if event["type"] != "element":
        return {}
    data = event["data"]
    if data["action"] == "set":
        return {"x": data["value"]}
    return {"locked": data["action"] == "lock"}


def _backend(events: tuple = ("click", "select", "relayout")) -> dict:
    view = {
        "label": "Rows", "run": _run, "on_event": _on_event, "events": events,
        "controls": [{"key": "locked", "label": "Locked", "kind": "switch"}, {"key": "mode", "label": "Mode", "kind": "select", "options": ["mouseup", "drag"]}],
    }  # fmt: skip
    other = {
        "label": "Other",
        "run": lambda values, context: [{"kind": "text", "data": str(values["x"])}],
    }
    group = {
        "label": "G",
        "controls": [
            {
                "key": "x",
                "label": "X",
                "kind": "slider",
                "default": 3,
                "min": 0,
                "max": 10,
                "step": 1,
            }
        ],
    }
    return {
        "id": "rows",
        "title": "Rows",
        "groups": {"g": group},
        "views": {"rows": view, "other": other},
    }


def _app(events: tuple = ("click", "select", "relayout")) -> tuple[Browser, dict]:
    RECEIVED.clear()
    app = dash_cockpit.build(_backend(events), title="t", elements={"rows": _rows})
    browser = Browser(app)
    return browser, browser.hydrate("")["ck-state"]["data"]


def _parts(browser: Browser, state: dict) -> dict[str, dict]:
    """Return the parts of the rows tile as drawn, by their ``on``."""
    body = browser.tile(state, "rows-2")
    return {i["on"]: i for i in ids_in(body, "el") if "on" in i}


def _x(state: dict) -> object:
    return state["nodes"][0]["values"].get("x")


def test_a_part_click_reaches_on_event_with_target_and_action():
    browser, state = _app()
    parts = _parts(browser, state)
    assert parts["click"] == {
        "type": "ck",
        "node": "rows-2",
        "role": "el",
        "key": "rows",
        "target": "a",
        "action": "lock",
        "on": "click",
        "drawn": "null",
    }
    # drawn with no click: nothing
    assert browser.events(
        state, pid(parts["click"]) + ".n_clicks", clicks=[(parts["click"], 0)]
    ) == (None, None, {})
    found, rev, _ = browser.events(
        state, pid(parts["click"]) + ".n_clicks", clicks=[(parts["click"], 1)]
    )
    assert RECEIVED == [
        {
            "type": "element",
            "source": "rows",
            "data": {"target": "a", "action": "lock", "value": None},
        }
    ]
    assert found["nodes"][1]["values"] == {"locked": True} and rev == 1
    # the redrawn part says what a click now does
    assert _parts(browser, found)["click"]["action"] == "unlock"


def test_a_slider_part_sets_on_release_and_a_redraw_sends_nothing():
    browser, state = _app()
    part = _parts(browser, state)["release"]
    assert part["drawn"] == "3"
    # a redraw (the drawn value, as int or float) sends nothing
    for drawn in (3, 3.0):
        assert browser.events(
            state, pid(part) + ".value", releases=[(part, drawn)]
        ) == (None, None, {})
    assert RECEIVED == []
    found, rev, live = browser.events(state, pid(part) + ".value", releases=[(part, 7)])
    assert RECEIVED == [
        {
            "type": "element",
            "source": "rows",
            "data": {"target": "a", "action": "set", "value": 7},
        }
    ]
    # written into the group, which every tile of it follows
    assert _x(found) == 7 and rev == 1 and live == {}
    assert _parts(browser, found)["release"]["drawn"] == "7"


def test_a_dragged_slider_holds_its_tile_until_released():
    browser, state = _app()
    state["nodes"][1]["values"]["mode"] = "drag"
    part = _parts(browser, state)["drag"]
    held = {"rows-2": {"hash": "drawn"}, "rows-3": {"hash": "drawn"}}
    # the redraw of a dragged slider sends nothing
    assert browser.events(state, pid(part) + ".drag_value", drags=[(part, 3, 3)]) == (
        None,
        None,
        {},
    )
    moved, _rev, live = browser.events(
        state, pid(part) + ".drag_value", drags=[(part, 5, 3)]
    )
    assert _x(moved) == 5 and live == "rows-2"
    # the router redraws the other tiles, not the held one
    assert set(browser.router(moved, held, live="rows-2")) == {"rows-3"}
    moved, _, live = browser.events(
        moved, pid(part) + ".drag_value", drags=[(part, 6, 3)], live="rows-2"
    )
    assert _x(moved) == 6 and live == {}
    # released at the last value: nothing more to write, the tile is let go and redrawn
    found, _rev, live = browser.events(
        moved, pid(part) + ".value", drags=[(part, 6, 6)], live="rows-2"
    )
    assert found is None and live is None
    assert "rows-2" in browser.router(moved, held, live=None)
    assert [e["data"]["value"] for e in RECEIVED] == [5, 6, 6]
    # released where it was drawn (moved there and back): let go too
    assert (
        browser.events(
            state, pid(part) + ".value", drags=[(part, 3, 3)], live="rows-2"
        )[2]
        is None
    )


def test_relayout_reaches_only_the_views_that_ask_for_it():
    zoom = {
        "node": "rows-2",
        "key": "fig",
        "data": {"xaxis.range[0]": 1, "xaxis.range[1]": 2},
        "n": 1,
    }
    browser, state = _app()
    found, _, _ = browser.events(state, "ck-relayout.data", relayout=zoom)
    assert [
        {"type": "relayout", "source": "fig", "data": zoom["data"]}
    ] == RECEIVED and found is None
    browser, state = _app(events=("click", "select"))
    assert browser.events(state, "ck-relayout.data", relayout=zoom) == (None, None, {})
    assert RECEIVED == []


def test_figure_clicks_reach_only_the_views_that_ask_for_them():
    figure = cid("rows-2", "el", "fig")
    browser, state = _app(events=("relayout",))
    browser.events(
        state, pid(figure) + ".clickData", figures=[(figure, {"points": [{"x": 1}]})]
    )
    assert RECEIVED == []
    browser, state = _app()
    browser.events(
        state, pid(figure) + ".clickData", figures=[(figure, {"points": [{"x": 1}]})]
    )
    assert [e["type"] for e in RECEIVED] == ["click"]


def test_the_relayout_filter_runs_in_the_browser():
    browser, _ = _app()
    clientside = [
        v for k, v in browser.app.callback_map.items() if k == "ck-relayout.data"
    ]
    assert (
        len(clientside) == 1
        and clientside[0]["inputs"][0]["property"] == "relayoutData"
    )
    assert "autosize" in json.dumps(browser.app._inline_scripts)


def test_slider_parts_are_sent_on_release():
    id_ = cid("n", "item", "rows")
    for mode, on in (("mouseup", "release"), ("drag", "drag")):
        drawn = to_json(slider(id_, "a", 2.5, 0, 5, 0.5, updatemode=mode))
        assert (
            drawn["props"]["updatemode"] == "mouseup"
            and drawn["props"]["id"]["on"] == on
            and drawn["props"]["id"]["drawn"] == "2.5"
        )
    assert isinstance(slider(id_, "a", 1, 0, 2), dcc.Slider)


def test_a_part_id_with_an_overlong_drawn_value_is_not_taken_as_a_redraw():
    from dash_cockpit.kit.ids import MAX_DRAWN

    browser, state = _app()
    part = _parts(browser, state)["release"]
    # forged: no part is drawn with an id this long, so its "drawn" proves no redraw
    value = "7" * (MAX_DRAWN + 1)
    forged = {**part, "drawn": json.dumps(value)}
    browser.events(state, pid(forged) + ".value", releases=[(forged, value)])
    # handled as a change: the event reaches the handler (its answer is coerced as ever)
    assert [e["data"]["value"] for e in RECEIVED] == [value]
