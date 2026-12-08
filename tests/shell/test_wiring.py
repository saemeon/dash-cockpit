"""The shell's wiring on the example backend, driven through Dash's update endpoint."""

import base64
import copy
import dataclasses
import io
import json
import logging
import random
import time
import urllib.parse
import zipfile
from pathlib import Path

import pytest
from shell_helpers import (
    Browser,
    applied,
    dispatch,
    ids_in,
    item,
    key_of,
    load_example,
    pid,
    to_json,
)

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.saved import decode_link, pin
from dash_cockpit.core.state import resolve
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import style

GOLDEN = Path(__file__).parent / "golden"
SERIES = {"walk-2", "walk-6", "walk-4", "walk-7"}


@pytest.fixture(scope="module")
def two():
    module = load_example("two_series")
    return module.app, module.START, {"walk": as_backend(module.BACKEND)}


def _drawn(
    browser: Browser, state: dict, pathname: str = "/"
) -> tuple[dict, dict[str, dict]]:
    """Return the page response and each tile's ``resolved`` data as drawn."""
    response = browser.page(state, pathname)
    held = {}

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            id_ = props.get("id")
            if isinstance(id_, dict) and id_.get("role") == "resolved":
                held[id_["node"]] = props.get("data")
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(response["ck-main"]["children"])
    assert all(v is None for v in held.values())
    # the router fills the empty stores, which runs each tile
    filled = browser.router(state, held)
    assert set(filled) == set(held)
    return response, filled


def _control(node: str, key: str) -> dict:
    return cid(node, "control", key)


def test_hydrate_draws_the_start_state(example):
    app = dash_cockpit.build(example.BACKEND, title="Random walk")
    browser = Browser(app)
    response = browser.hydrate("")
    state = response["ck-state"]["data"]
    assert [n["id"] for n in state["nodes"]] == [
        "walk-1",
        "walk-2",
        "walk-3",
        "walk-4",
    ] and response["ck-notes"]["children"] == ""
    page, held = _drawn(browser, state)
    assert sorted(held) == ["walk-2", "walk-3", "walk-4"]
    assert [i["key"] for i in ids_in(page["ck-navbar"]["children"], "control")] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    assert len(page["ck-nav"]["children"]) == 1
    # the same page again: nothing is redrawn
    assert browser.page(state, "/", page["ck-drawn"]["data"]) == {}
    body = browser.tile(state, "walk-2", held["walk-2"])
    assert ids_in(body, "el") == [cid("walk-2", "el", "line")]


def test_a_group_change_updates_its_tiles_and_no_other(two):
    app, start, _ = two
    browser = Browser(app)
    _, held = _drawn(browser, start)
    assert sorted(held) == ["walk-2", "walk-4", "walk-5", "walk-6", "walk-7"]
    present = [(_control("walk-1", "noise"), 2.0)]
    state = browser.sync(start, present, _control("walk-1", "noise"))
    assert state["nodes"][0]["values"] == {"noise": 2.0}
    assert set(browser.router(state, held)) == SERIES
    # the nested group's seed reaches its own tiles only
    state = browser.sync(
        start, [(_control("walk-3", "seed"), 5)], _control("walk-3", "seed")
    )
    assert set(browser.router(state, held)) == {"walk-4", "walk-7"}
    # a tile's own setting reaches that tile only; a switch's [True] is True
    state = browser.sync(
        start, [(_control("walk-2", "log"), [True])], _control("walk-2", "log")
    )
    assert state["nodes"][1]["values"] == {"log": True} and set(
        browser.router(state, held)
    ) == {"walk-2"}


def test_a_control_being_drawn_writes_nothing(two):
    app, start, _ = two
    browser = Browser(app)
    assert (
        browser.sync(
            start,
            [(_control("walk-1", "noise"), 1.0), (_control("walk-2", "log"), [])],
            _control("walk-2", "log"),
        )
        is None
    )
    # an undeclared key, or a key of a node that does not exist, is dropped
    assert (
        browser.sync(
            start, [(_control("walk-2", "seed"), 9)], _control("walk-2", "seed")
        )
        is None
    )
    assert (
        browser.sync(
            start, [(_control("nobody", "seed"), 9)], _control("nobody", "seed")
        )
        is None
    )
    # out of range: coerced
    state = browser.sync(
        start, [(_control("walk-1", "months"), 9999)], _control("walk-1", "months")
    )
    assert state["nodes"][0]["values"]["months"] == 240


def _link(
    app: object,
    state: dict,
    *,
    pathname: str = "/walk-1",
    follow: bool = False,
    notes: bool = False,
) -> str | tuple[str, str]:
    key = key_of(app, "..ck-copy.content")
    states = [
        item("ck-state", "data", state),
        item("ck-url", "pathname", pathname),
        item("ck-url", "href", "http://localhost:8050" + pathname + "?s=old"),
        item("ck-sparse", "checked", follow),
    ]
    outputs = [
        item("ck-copy", "content", out=True),
        item("ck-link", "href", out=True),
        item("ck-notes", "children", out=True),
    ]
    response = dispatch(
        app,
        key,
        [item("ck-copy", "n_clicks", 1)],
        states,
        outputs,
        ["ck-copy.n_clicks"],
    )
    if notes:
        return response["ck-copy"]["content"], response["ck-notes"]["children"]
    return response["ck-copy"]["content"]


def test_a_link_too_long_is_refused_with_a_note(two):
    app, start, _ = two
    long = copy.deepcopy(start)
    # values no control declares travel unchanged, and do not compress
    rng = random.Random(0)
    long["nodes"][0]["values"]["pad"] = [
        format(rng.getrandbits(64), "x") for _ in range(3000)
    ]
    url, note = _link(app, long, notes=True)
    assert url == "" and note.startswith("No link: link too long") and "preset" in note
    # the same state in a sparse link is too long too: never a silent fallback
    assert _link(app, long, follow=True, notes=True)[0] == ""


def test_a_link_round_trip_gives_the_same_state(two):
    app, start, backends = two
    url = _link(app, start)
    golden = (GOLDEN / "two_series_link.txt").read_text().strip()
    search = "?" + urllib.parse.urlsplit(url).query
    # the link holds what the golden (plain) link holds, compressed; the loose tile
    # walk-5 also pins the group keys it reads at their defaults (D8)
    expected = decode_link(golden)
    loose = next(n for n in expected[0]["nodes"] if n["id"] == "walk-5")
    loose["values"] = {"months": 60, "noise": 1.0, "seed": 1, "trend": 0.2}
    assert (
        url.startswith("http://localhost:8050/walk-1?s=z.")
        and decode_link(search) == expected
    )
    response = Browser(app).hydrate(search)
    assert (
        response["ck-state"]["data"] == pin(start, backends)
        and response["ck-url"]["pathname"] == "/walk-1"
    )
    # the same link again: the same token
    assert _link(app, response["ck-state"]["data"]) == url
    # sparse: shorter, the same values in force
    sparse = _link(app, start, follow=True)
    found, _, _ = decode_link("?" + urllib.parse.urlsplit(sparse).query)
    assert len(sparse) < len(url)
    for node in ("walk-2", "walk-4", "walk-5", "walk-7"):
        assert resolve(found, node, backends)[0] == resolve(start, node, backends)[0]


def test_a_link_that_cannot_be_read_opens_the_start_with_a_note(two):
    app, start, _backends = two
    response = Browser(app).hydrate("?s=@@not-a-token")
    assert response["ck-state"]["data"] == start and response["ck-notes"][
        "children"
    ].startswith("Link:")


def test_an_unknown_backend_in_a_link_draws_a_note(two):
    app, start, _ = two
    state = copy.deepcopy(start)
    state["nodes"].append(
        {"id": "gone-1", "backend": "gone", "view": "x", "values": {"a": 1}}
    )
    browser = Browser(app)
    _, held = _drawn(browser, state)
    body = to_json(browser.tile(state, "gone-1", held["gone-1"]))
    assert "Not available" in json.dumps(body) and "ck-note" in json.dumps(body)


def test_a_failing_view_draws_a_note_and_logs(example, caplog):
    def broken(values, context):
        raise ZeroDivisionError("hidden")

    backend = {
        **example.BACKEND,
        "views": {
            **example.BACKEND["views"],
            "broken": {"label": "Broken", "run": broken},
        },
    }
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    broken_id = next(n["id"] for n in state["nodes"] if n.get("view") == "broken")
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        body = json.dumps(to_json(browser.tile(state, broken_id)))
    assert "could not be computed" in body and "hidden" not in body
    assert "ZeroDivisionError: hidden" in caplog.text


def test_a_backend_that_cannot_be_read_is_named_and_the_rest_runs(example):
    app = dash_cockpit.build([example.BACKEND, {"id": "bad id"}], title="T")
    layout = json.dumps(to_json(app.layout))
    assert "Not available: bad id" in layout


def test_settings_and_own(two):
    app, start, _ = two
    response = Browser(app).settings(start, "walk-4", ["walk-2", "walk-4", "walk-3"])
    assert (
        response["ck-drawer"]["opened"] is True
        and response["ck-open"]["data"] == "walk-4"
    )
    body = response["ck-drawer-body"]["children"]
    assert [i["key"] for i in ids_in(body, "control")] == ["log"]
    assert [i["key"] for i in ids_in(body, "own")] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    # Own on: the tile copies the inherited value (seed 2 from walk-3) and shows its control
    own_key = Browser(app).by_input("own")
    switches = [cid("walk-4", "own", k) for k in ("seed", "months", "trend", "noise")]
    response = dispatch(
        app, own_key, [[item(s, "checked", s["key"] == "seed") for s in switches]], [item("ck-state", "data", start), item("ck-place", "data", None)],
        [item("ck-state", "data", out=True), item("ck-drawer-body", "children", out=True), item("ck-aside-body", "children", out=True)], [pid(switches[0]) + ".checked"],
    )  # fmt: skip
    state = applied(start, response["ck-state"]["data"])
    assert next(n for n in state["nodes"] if n["id"] == "walk-4")["values"] == {
        "seed": 2
    }
    assert ("walk-4", "seed") in [
        (i["node"], i["key"])
        for i in ids_in(response["ck-drawer-body"]["children"], "control")
    ]
    # the tile's own seed now wins over its group's
    browser = Browser(app)
    _, held = _drawn(browser, start)
    changed = browser.sync(
        state, [(_control("walk-4", "seed"), 7)], _control("walk-4", "seed")
    )
    assert set(browser.router(changed, held)) == {"walk-4"}
    # Own off: the key goes
    response = dispatch(
        app, own_key, [[item(s, "checked", False) for s in switches]], [item("ck-state", "data", changed), item("ck-place", "data", None)],
        [item("ck-state", "data", out=True), item("ck-drawer-body", "children", out=True), item("ck-aside-body", "children", out=True)], [pid(switches[0]) + ".checked"],
    )  # fmt: skip
    assert (
        next(
            n
            for n in applied(changed, response["ck-state"]["data"])["nodes"]
            if n["id"] == "walk-4"
        )["values"]
        == {}
    )


def test_download_is_server_side(two):
    app, start, _ = two
    key = key_of(app, "..ck-download.data")
    menus = [cid(n, "menu", "download") for n in ("walk-2", "walk-6")]

    def click(node: str) -> dict:
        inputs = [[item(m, "n_clicks", 1 if m["node"] == node else 0) for m in menus]]
        changed = [pid(cid(node, "menu", "download")) + ".n_clicks"]
        return dispatch(
            app,
            key,
            inputs,
            [item("ck-state", "data", start)],
            [
                item("ck-download", "data", out=True),
                item("ck-notes", "children", out=True),
            ],
            changed,
        )

    data = click("walk-2")["ck-download"]["data"]
    assert data["filename"] == "line-walk-2-line.csv"
    assert base64.b64decode(data["content"]).decode().startswith("month,level")
    # two tables (summary has one; text has none): one CSV
    data = click("walk-6")["ck-download"]["data"]
    assert data["filename"].endswith(".csv")


def test_exporters_add_house_style_files(example):
    def line(values, context):
        return [
            {
                "kind": "figure",
                "data": {},
                "table": {"columns": ["a"], "rows": [[1]]},
                "export_kind": "house",
                "id": "x",
            }
        ]

    backend = {**example.BACKEND, "views": {"line": {"label": "L", "run": line}}}
    app = dash_cockpit.build(
        backend, title="T", exporters={"house": ("svg", lambda table, title: b"<svg/>")}
    )
    state = Browser(app).hydrate("")["ck-state"]["data"]
    key = key_of(app, "..ck-download.data")
    menu = cid("walk-2", "menu", "download")
    response = dispatch(
        app,
        key,
        [[item(menu, "n_clicks", 1)]],
        [item("ck-state", "data", state)],
        [item("ck-download", "data", out=True), item("ck-notes", "children", out=True)],
        [pid(menu) + ".n_clicks"],
    )
    data = response["ck-download"]["data"]
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(data["content"]))).namelist()
    assert data["filename"] == "line-walk-2.zip" and names == [
        "line-walk-2-x.csv",
        "line-walk-2-x.svg",
    ]


def test_every_fixed_id_a_callback_names_is_in_the_layout(two):
    app, _, _ = two
    drawn = set()

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            if isinstance(props.get("id"), str):
                drawn.add(props["id"])
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(to_json(app.layout))
    named = set()
    for callback in app.callback_map.values():
        for spec in [*callback["inputs"], *callback["state"]]:
            if not spec["id"].startswith("{"):  # a pattern matches what a page draws
                named.add(spec["id"])
    named |= {
        k.split(".")[0].strip(".") for k in app.callback_map if k.startswith("..")
    } - {""}
    assert (
        named <= drawn | {"ck-main"}
        and {"ck-state", "ck-url", "ck-drawer", "ck-download"} <= drawn
    )


def test_twenty_tiles_within_budget(example, capsys):
    nodes = [{"id": "walk-1", "backend": "walk", "group": "series", "values": {}}]
    views = ["line", "growth", "summary"]
    nodes += [
        {
            "id": f"walk-{i + 2}",
            "backend": "walk",
            "view": views[i % 3],
            "parent": "walk-1",
            "values": {},
        }
        for i in range(20)
    ]
    start = {"v": 1, "nodes": nodes}
    app = dash_cockpit.build(example.BACKEND, title="T", start=start)
    browser = Browser(app)
    began = time.perf_counter()
    state = browser.hydrate("")["ck-state"]["data"]
    _, held = _drawn(browser, state)
    first = [browser.tile(state, n, held[n]) for n in held]
    first_render = time.perf_counter() - began
    began = time.perf_counter()
    changed = browser.sync(
        state, [(_control("walk-1", "noise"), 2.5)], _control("walk-1", "noise")
    )
    updated = browser.router(changed, held)
    bodies = [browser.tile(changed, n, updated[n]) for n in updated]
    per_change = time.perf_counter() - began
    size = len(json.dumps(changed))
    payload = sum(len(json.dumps(to_json(b))) for b in bodies)
    with capsys.disabled():
        print(f"\n20 tiles: first render {first_render * 1000:.0f} ms (hydrate, page, 20 tiles); per change {per_change * 1000:.0f} ms "
              f"(sync, 1 router request, {len(updated)} tile requests); ck-state {size} bytes; tile bodies {payload // 1024} kB")  # fmt: skip
    assert len(first) == 20 and len(updated) == 20 and size < 50_000


def test_a_click_on_the_level_writes_months_into_the_group(two):
    app, start, _backends = two
    browser = Browser(app)
    _, held = _drawn(browser, start)
    figures = [
        (cid("walk-2", "el", "line"), {"points": [{"x": 37, "y": 101.0}]}),
        (cid("walk-4", "el", "line"), None),
    ]
    state, rev = browser.event(start, figures, [], pid(figures[0][0]) + ".clickData")
    # months is the root group's: every tile of both series follows; the loose tile does not
    assert state["nodes"][0]["values"] == {"months": 36} and rev == 1
    assert set(browser.router(state, held)) == SERIES
    # the drawn group control takes the new value
    drawn = [
        (cid("walk-1", "control", "months"), 60),
        (cid("walk-1", "control", "seed"), 1),
    ]
    assert browser.follow(state, drawn) == {("walk-1", "months"): 36}
    # a click on the nested series' level writes into the nearest group declaring months: walk-3
    state, _ = browser.event(
        start,
        [(cid("walk-4", "el", "line"), {"points": [{"x": 100}]})],
        [],
        pid(cid("walk-4", "el", "line")) + ".clickData",
    )
    assert next(n for n in state["nodes"] if n["id"] == "walk-3")["values"] == {
        "seed": 2,
        "months": 96,
    }
    assert set(browser.router(state, held)) == {"walk-4", "walk-7"}


def test_an_action_fires_its_groups_hook_once(two):
    app, start, _ = two
    browser = Browser(app)
    changed = copy.deepcopy(start)
    changed["nodes"][0]["values"] = {"noise": 3.0, "months": 24}
    button = cid("walk-1", "action", "reset")
    state, rev = browser.event(changed, [], [(button, 1)], pid(button) + ".n_clicks")
    assert (
        state["nodes"][0]["values"]
        == {"noise": 1.0, "months": 60, "seed": 1, "trend": 0.2}
        and rev == 1
    )
    # a second click on defaults changes nothing
    assert browser.event(state, [], [(button, 2)], pid(button) + ".n_clicks") == (
        None,
        None,
    )


def test_events_without_a_hook_or_value_change_nothing(two):
    app, start, _ = two
    browser = Browser(app)
    growth = cid("walk-7", "el", "growth")
    assert browser.event(
        start, [(growth, {"points": [{"x": 0.01}]})], [], pid(growth) + ".clickData"
    ) == (None, None)
    line = cid("walk-2", "el", "line")
    assert browser.event(start, [(line, None)], [], pid(line) + ".clickData") == (
        None,
        None,
    )


def test_when_visibility_follows_the_state(example):
    backend = {
        **example.BACKEND,
        "views": {"line": {**example.BACKEND["views"]["line"], "controls": [
            {"key": "log", "label": "Log", "kind": "switch"},
            {"key": "base", "label": "Base", "kind": "select", "options": [10, 2], "when": ["log", [True]]},
        ]}},
    }  # fmt: skip
    app = dash_cockpit.build(backend, title="T")
    state = Browser(app).hydrate("")["ck-state"]["data"]
    key = key_of(app, '"role":"box"')
    boxes = [cid("walk-2", "box", "log"), cid("walk-2", "box", "base")]

    def styles(state: dict, before: list) -> dict:
        response = dispatch(
            app,
            key,
            [item("ck-state", "data", state)],
            [[item(b, "style", s) for b, s in zip(boxes, before, strict=True)]],
            [item(b, "style", out=True) for b in boxes],
            ["ck-state.data"],
        )
        return {json.loads(k)["key"]: v["style"] for k, v in response.items()}

    shown = {"marginBottom": "12px"}
    assert styles(state, [shown, shown]) == {"base": {"display": "none"}}
    on = copy.deepcopy(state)
    next(n for n in on["nodes"] if n["id"] == "walk-2")["values"]["log"] = True
    assert styles(on, [shown, {"display": "none"}]) == {"base": shown}


def test_the_navbar_scrolls(example):
    layout = to_json(dash_cockpit.build(example.BACKEND, title="Random walk").layout)
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            if node.get("type") == "AppShellNavbar":
                found.append(node["props"])
            for value in node.get("props", {}).values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(layout)
    # the panel scrolls beside the rail: a group's controls may be longer than the window
    (navbar,) = found
    assert [c["props"]["className"] for c in navbar["children"]] == [
        "ck-nav-rail",
        "ck-wide ck-nav-panel",
    ]
    assert ".ck-nav-panel { flex: 1; min-width: 0; overflow-y: auto;" in style.STYLE


def test_the_settings_offer_own_only_for_ownable_keys(two):
    from dash_cockpit.shell import panels

    _, start, backends = two
    walk = backends["walk"]
    line = dataclasses.replace(walk.views["line"], ownable=("months",))
    limited = {"walk": dataclasses.replace(walk, views={**walk.views, "line": line})}
    tile = next(n["id"] for n in start["nodes"] if n.get("view") == "line")
    assert [i["key"] for i in ids_in(panels.body(start, tile, backends), "own")] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    assert [i["key"] for i in ids_in(panels.body(start, tile, limited), "own")] == [
        "months"
    ]


def test_controls_are_drawn_by_section(example):
    from dash_cockpit.shell import panels

    group = example.BACKEND["groups"]["series"]
    controls = [
        {
            **c,
            "section": {
                "seed": "",
                "months": "Length",
                "trend": "Shape",
                "noise": "Shape",
            }.get(c["key"], ""),
        }
        for c in group["controls"]
    ]
    controls.append(
        {
            "key": "spike",
            "label": "Spike",
            "kind": "number",
            "section": "Extra",
            "when": ["noise", [5.0]],
        }
    )
    backend = {**example.BACKEND, "groups": {"series": {**group, "controls": controls}}}
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    navbar = browser.page(state)["ck-navbar"]["children"]
    # the unsectioned controls first, then a section each in first-seen order, the first open
    assert [i["key"] for i in ids_in(navbar, "box")][:2] == ["seed", "reset"]
    sections = [i["key"] for i in ids_in(navbar, "section")]
    assert sections == ["Length", "Shape", "Extra"]
    accordion = next(n for n in to_json(navbar) if n.get("type") == "Accordion")[
        "props"
    ]
    assert accordion["value"] == ["Length"] and accordion["keepMounted"] is True
    # a section whose controls are all hidden is hidden, and shown with them
    key = key_of(app, '"role":"section"')
    ids = [cid("walk-1", "section", name) for name in sections]

    def styles(state: dict) -> dict:
        response = dispatch(
            app,
            key,
            [item("ck-state", "data", state)],
            [[item(i, "style", None) for i in ids]],
            [item(i, "style", out=True) for i in ids],
            ["ck-state.data"],
        )
        return {json.loads(k)["key"]: v["style"] for k, v in response.items()}

    assert styles(state) == {"Length": {}, "Shape": {}, "Extra": {"display": "none"}}
    noisy = copy.deepcopy(state)
    noisy["nodes"][0]["values"]["noise"] = 5.0
    assert styles(noisy)["Extra"] == {}
    # the settings drawer: the inherited controls by their sections too
    tile = next(n["id"] for n in state["nodes"] if n.get("view") == "line")
    drawer = panels.body(state, tile, {"walk": as_backend(backend)})
    assert [i["key"] for i in ids_in(drawer, "section")] == [
        "from:Length",
        "from:Shape",
        "from:Extra",
    ]


def test_a_lazy_backend_loads_once_on_the_first_visit_of_its_page(example, caplog):

    from dash_cockpit.core.backend import Lazy

    calls = []

    def load():
        calls.append(1)
        time.sleep(0.05)
        return example.BACKEND

    def broken():
        raise RuntimeError("secret detail")

    start = {"v": 1, "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "values": {}},
        {"id": "walk-2", "backend": "walk", "view": "line", "parent": "walk-1", "values": {}},
        {"id": "gone-1", "backend": "gone", "group": "g", "values": {}},
        {"id": "gone-2", "backend": "gone", "view": "v", "parent": "gone-1", "values": {}},
    ]}  # fmt: skip
    lazy = [
        Lazy("walk", load, "Random walk"),
        {"id": "gone", "load": broken, "title": "Gone"},
    ]
    app = dash_cockpit.build(lazy, title="T", start=start)
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert calls == []
    # the first visit loads its page's backend only; the links name the other by its lazy title
    page = browser.page(state, "/walk-1")
    assert calls == [1] and "Gone" in json.dumps(page["ck-nav"]["children"])
    assert [i["key"] for i in ids_in(page["ck-navbar"]["children"], "control")] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    assert ids_in(browser.tile(state, "walk-2"), "el") == [cid("walk-2", "el", "line")]
    # a backend that fails to load: a note on its page and in its tiles, the reason in the log
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        failed = browser.page(state, "/gone-1")
    text = json.dumps(failed["ck-main"]["children"])
    assert (
        "Gone: could not be loaded (see the log)." in text
        and "secret detail" not in text
    )
    assert "secret detail" in caplog.text
    assert "Not available" in json.dumps(browser.tile(state, "gone-2"))


def test_a_lazy_backend_is_loaded_once_under_concurrent_lookups(example):
    import threading

    from dash_cockpit.core.backend import Lazy
    from dash_cockpit.shell.app import load

    calls = []

    def slow():
        calls.append(1)
        time.sleep(0.05)
        return example.BACKEND

    found, failures = load([Lazy("walk", slow)])
    assert failures == {} and "walk" in found and found.pending("walk") and calls == []
    threads = [threading.Thread(target=found.get, args=("walk",)) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert calls == [1] and not found.pending("walk") and found["walk"].id == "walk"
    # another id than its own is a failure, once
    wrong, _ = load([Lazy("other", lambda: example.BACKEND)])
    assert (
        wrong.get("other") is None
        and "not 'other'" in wrong.failure("other")
        and wrong.get("other") is None
    )


def test_without_a_start_the_lazy_backends_load_at_build(example):
    from dash_cockpit.core.backend import Lazy

    app = dash_cockpit.build([Lazy("walk", lambda: example.BACKEND)], title="T")
    state = Browser(app).hydrate("")["ck-state"]["data"]
    assert [n["id"] for n in state["nodes"]] == ["walk-1", "walk-2", "walk-3", "walk-4"]


def test_a_tile_spans_its_views_width_or_its_nodes(example):
    backend = {
        **example.BACKEND,
        "views": {
            **example.BACKEND["views"],
            "line": {**example.BACKEND["views"]["line"], "span": "full"},
        },
    }
    app = dash_cockpit.build(backend, title="Random walk")
    assert ".ck-span-full" in app.index_string and ".ck-span-2" in app.index_string
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]

    def classes(state: dict) -> dict[str, str]:
        found = {}

        def walk(node: object) -> None:
            if isinstance(node, list):
                for child in node:
                    walk(child)
            elif isinstance(node, dict):
                props = node.get("props", node)
                if "ck-tile" in str(props.get("className", "")):
                    found[ids_in(props, "body")[0]["node"]] = props["className"]
                for value in props.values():
                    if isinstance(value, list | dict):
                        walk(value)

        walk(browser.page(state)["ck-main"]["children"])
        return found

    assert classes(state) == {
        "walk-2": "ck-tile ck-span-full",
        "walk-3": "ck-tile ck-span-1",
        "walk-4": "ck-tile ck-span-1",
    }
    # a node's span overrides the view's, and a change of it redraws the page
    state["nodes"][1]["span"] = 1
    state["nodes"][2]["span"] = 2
    drawn = browser.page(state)["ck-drawn"]["data"]
    assert (
        classes(state)["walk-2"] == "ck-tile ck-span-1"
        and classes(state)["walk-3"] == "ck-tile ck-span-2"
    )
    state["nodes"][2]["span"] = "full"
    assert browser.page(state, drawn=drawn)["ck-drawn"]["data"] != drawn


def test_a_registered_element_kind_is_drawn_by_its_renderer(example):
    from dash import html

    def summary(values: dict, context: dict) -> list:
        return [
            {"kind": "chips", "id": "binds", "data": {"items": ["a", "b"]}},
            {"kind": "gauge", "data": 1},
        ]

    backend = {
        **example.BACKEND,
        "views": {"summary": {"label": "Summary", "run": summary}},
    }
    app = dash_cockpit.build(
        backend,
        title="t",
        elements={
            "chips": lambda element, id_: html.Ul(
                [html.Li(i) for i in element["data"]["items"]], id=id_
            )
        },
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    body = to_json(browser.tile(state, "walk-2"))
    assert body[0]["props"]["children"][0]["type"] == "Ul" and body[0]["props"][
        "children"
    ][0]["props"]["id"] == cid("walk-2", "item", "binds")
    assert (
        body[1]["props"]["className"] == "ck-note"
        and "gauge" in body[1]["props"]["children"]
    )
    with pytest.raises(ValueError, match="element kind"):
        dash_cockpit.build(backend, title="t", elements={"chips": None})


def test_a_drag_slider_is_drawn_so_and_its_moves_are_written(example):
    series = [
        {**c, "updatemode": "drag"} if c["key"] == "trend" else c
        for c in example.SERIES
    ]
    backend = {
        **example.BACKEND,
        "groups": {
            "series": {**example.BACKEND["groups"]["series"], "controls": series}
        },
    }
    browser = Browser(dash_cockpit.build(backend, title="t"))
    state = browser.hydrate("")["ck-state"]["data"]

    def sliders(node: object, found: dict) -> dict:
        if isinstance(node, list):
            for child in node:
                sliders(child, found)
        elif isinstance(node, dict):
            props = node.get("props", node)
            if node.get("type") == "Slider":
                found[props["id"]["key"]] = props["updatemode"]
            for value in props.values():
                if isinstance(value, list | dict):
                    sliders(value, found)
        return found

    assert sliders(browser.page(state)["ck-navbar"]["children"], {}) == {
        "months": "mouseup",
        "trend": "drag",
        "noise": "mouseup",
    }
    trend = _control("walk-1", "trend")
    found = browser.sync(state, [(trend, 0.5)], trend)
    assert found["nodes"][0]["values"]["trend"] == 0.5 and browser.rev is None


def test_a_failing_view_shows_its_error_folded_only_in_debug(example):
    def broken(values, context):
        raise ZeroDivisionError("hidden")

    backend = {
        **example.BACKEND,
        "views": {
            **example.BACKEND["views"],
            "broken": {"label": "Broken", "run": broken},
        },
    }
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    broken_id = next(n["id"] for n in state["nodes"] if n.get("view") == "broken")
    app.server.debug = True
    try:
        body = json.dumps(to_json(browser.tile(state, broken_id)))
    finally:
        app.server.debug = False
    assert "Show error" in body and "ZeroDivisionError: hidden" in body


def test_a_group_or_view_names_sections_that_start_folded(example):
    from dash_cockpit.shell import panels

    group = example.BACKEND["groups"]["series"]
    names = {"months": "Length", "trend": "Shape", "noise": "Shape"}
    controls = [{**c, "section": names.get(c["key"], "")} for c in group["controls"]]
    # "Length" comes first but starts folded: the next one, "Shape", opens
    folded = {**group, "controls": controls, "folded": ["Length"]}
    backend = {**example.BACKEND, "groups": {"series": folded}}
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    navbar = browser.page(state)["ck-navbar"]["children"]
    accordion = next(n for n in to_json(navbar) if n.get("type") == "Accordion")
    assert accordion["props"]["value"] == ["Shape"]
    # the drawer's inherited sections fold as their group says
    tile = next(n["id"] for n in state["nodes"] if n.get("view") == "line")
    drawer = to_json(panels.body(state, tile, {"walk": as_backend(backend)}))
    inherited = next(n for n in drawer if n.get("type") == "Accordion")
    assert inherited["props"]["value"] == ["from:Shape"]
    # every section folded: none opens
    both = {**folded, "folded": ["Length", "Shape"]}
    backend = {**example.BACKEND, "groups": {"series": both}}
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    navbar = browser.page(browser.hydrate("")["ck-state"]["data"])["ck-navbar"]
    accordion = next(
        n for n in to_json(navbar["children"]) if n.get("type") == "Accordion"
    )
    assert accordion["props"]["value"] == []
