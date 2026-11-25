"""The palette in the shell, driven through Dash's update endpoint: the header button, the dialog, the shortcut, opening it (its commands), and a command run on the server (a preset loaded)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from shell_helpers import applied, dispatch, item, key_of, load_example, to_json

import dash_cockpit
from dash_cockpit import palette, presets
from dash_cockpit.palette import ui
from dash_cockpit.presets import actions
from dash_cockpit.shell.app import load


def _app(**build):
    pages = load_example("pages")
    app = dash_cockpit.build(
        pages.SCENARIO,
        title="T",
        start=pages.START,
        pages=pages.PAGES,
        palette=palette.plugin(),
        **build,
    )
    return app, pages


def _ids(tree):
    found = []

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            found.append(props.get("id"))
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(tree)
    return found


def test_the_palette_has_a_header_button_a_dialog_and_a_shortcut():
    app, _ = _app()
    ids = _ids(to_json(app.layout))
    assert ids.index(ui.BUTTON) < ids.index("ck-sparse")
    assert {ui.MODAL, ui.SELECT, ui.ENTRIES, ui.RUN} <= set(ids)
    # Ctrl+K and Cmd+K open the dialog, from the index page's head
    assert "keydown" in app.index_string and "metaKey" in app.index_string
    assert ui.MODAL in app.index_string
    # Escape in the list closes it
    assert "Escape" in app.index_string and ui.SELECT in app.index_string


def test_without_the_plugin_there_is_no_palette():
    pages = load_example("pages")
    app = dash_cockpit.build(
        pages.SCENARIO, title="T", start=pages.START, pages=pages.PAGES
    )
    assert ui.MODAL not in _ids(to_json(app.layout))
    assert "metaKey" not in app.index_string


def _open(app, state, pathname="/detail", opened=True):
    outputs = [
        item(ui.ENTRIES, "data", out=True),
        item(ui.SELECT, "data", out=True),
        item(ui.SELECT, "value", out=True),
        item(ui.SELECT, "searchValue", out=True),
    ]
    return dispatch(
        app,
        key_of(app, f"{ui.ENTRIES}.data", f"{ui.SELECT}.data"),
        [item(ui.MODAL, "opened", opened)],
        [item("ck-state", "data", state), item("ck-url", "pathname", pathname)],
        outputs,
        [f"{ui.MODAL}.opened"],
    )


def test_opening_lists_the_commands():
    app, pages = _app()
    response = _open(app, pages.START)
    entries = response[ui.ENTRIES]["data"]
    values = [e["value"] for e in entries]
    assert values[:4] == ["page:overview", "page:detail", "page:board", "page:baseline"]
    assert "settings:walk-3" in values and "copy-link" in values
    groups = [g["group"] for g in response[ui.SELECT]["data"]]
    assert groups[0] == "Pages" and "Actions" in groups
    assert (
        response[ui.SELECT]["value"] is None
        and response[ui.SELECT]["searchValue"] == ""
    )
    # closing the dialog changes nothing
    assert _open(app, pages.START, opened=False) == {}


def test_a_server_command_loads_a_preset():
    store = presets.MemoryStore()
    app, pages = _app(presets=presets.plugin(store))
    held = pages.START
    backends, _ = load(pages.SCENARIO)
    chosen, _ = actions.save(store, held, backends, "calm")
    value = f"presets:load:{chosen}"
    assert value in [e["value"] for e in _open(app, held)[ui.ENTRIES]["data"]]
    outputs = [
        item("ck-state", "data", out=True),
        item("ck-rev", "data", out=True),
        item("ck-notes", "children", out=True),
        item("ck-landing", "data", out=True),
    ]
    response = dispatch(
        app,
        _run_key(app),
        [item(ui.RUN, "data", {"value": value, "n": 1})],
        [
            item("ck-state", "data", held),
            item("ck-rev", "data", 3),
            item("ck-url", "pathname", "/"),
        ],
        outputs,
        [f"{ui.RUN}.data"],
    )
    assert applied(held, response["ck-state"]["data"]) == actions.load(store, chosen)[0]
    assert response["ck-rev"]["data"] == 4
    assert response["ck-notes"]["children"].startswith("Loaded: ")


def _run_key(app):
    found = [
        k
        for k, v in app.callback_map.items()
        if any(i["id"] == ui.RUN for i in v["inputs"])
    ]
    assert len(found) == 1, found
    return found[0]


def test_choosing_an_entry_runs_in_the_browser():
    app, _ = _app()
    # the choice closes the dialog and acts there; a server command goes to RUN
    found = [
        c
        for c in app._callback_list
        if c.get("clientside_function") and f"{ui.SELECT}.value" in c["output"]
    ]
    assert len(found) == 1
    assert (
        f"{ui.MODAL}.opened" in found[0]["output"]
        and f"{ui.RUN}.data" in found[0]["output"]
    )
