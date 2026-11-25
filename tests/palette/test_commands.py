"""The palette's commands: pages, the current page's tile settings, the shell's actions, and the commands of plug-ins, checked; a command's run."""

import sys
from pathlib import Path

import pytest

from dash_cockpit.core.saved import write_preset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from shell_helpers import load_example

import dash_cockpit
from dash_cockpit import palette, presets
from dash_cockpit.kit.ids import cid
from dash_cockpit.palette import commands as cmd
from dash_cockpit.presets import actions
from dash_cockpit.shell.context import Cockpit


def _cockpit(**build):
    """Return the cockpit of the pages example (``Cockpit``) and its start state."""
    pages = load_example("pages")
    captured = []

    class Probe:
        def head(self):
            return ""

        def header(self):
            return []

        def dialogs(self):
            return []

        def register(self, app, cockpit):
            captured.append(cockpit)

    dash_cockpit.build(
        pages.SCENARIO,
        title="T",
        start=pages.START,
        pages=pages.PAGES,
        regions={"walk-1": "left"},
        palette=Probe(),
        **build,
    )
    cockpit = captured[0]
    return cockpit, cockpit.start


def _by_value(found):
    return {c["value"]: c for c in found}


def test_a_tile_without_settings_has_no_settings_command():
    cockpit, state = _cockpit()
    found = _by_value(cmd.commands(cockpit, state, "/overview"))
    # the context line: no controls and no key to own, so its settings would be empty
    assert "settings:walk-7" not in found
    # the summary: no controls of its own, but it may own the group's keys
    assert "settings:walk-4" in found


def test_every_page_is_a_command_that_goes_to_its_path():
    cockpit, state = _cockpit()
    found = [
        c for c in cmd.commands(cockpit, state, "/overview") if c["group"] == "Pages"
    ]
    assert [c["label"] for c in found] == ["Overview", "Detail", "Board", "Baseline"]
    assert found[1]["set"] == ["ck-url", "pathname", "/detail"]
    assert found[1]["value"] == "page:detail"


def test_the_current_page_tiles_settings_are_commands():
    cockpit, state = _cockpit()
    found = _by_value(cmd.commands(cockpit, state, "/detail"))
    tiles = [v for v in found if v.startswith("settings:")]
    # the detail page places walk-2, walk-3 and walk-4; the baseline's walk-6 is not here
    assert tiles == ["settings:walk-2", "settings:walk-3", "settings:walk-4"]
    assert found["settings:walk-3"]["click"] == cid("walk-3", "menu", "settings")
    assert found["settings:walk-3"]["label"].startswith("Settings: ")
    # no path: the first page
    first = [
        v
        for v in _by_value(cmd.commands(cockpit, state, "/"))
        if v.startswith("settings:")
    ]
    assert first == ["settings:walk-2", "settings:walk-4"]


def test_the_shell_actions_are_commands():
    cockpit, state = _cockpit()
    found = _by_value(cmd.commands(cockpit, state, "/"))
    assert found["copy-link"]["click"] == "ck-copy"
    assert found["toggle-sidebar"]["click"] == "ck-toggle-left"
    assert found["toggle-settings"]["click"] == "ck-toggle-right"
    assert found["scheme:dark"]["set"] == ["ck-scheme-choice", "value", "dark"]
    assert {"scheme:light", "scheme:auto"} <= set(found)
    # no report and no presets plug-in: none of their commands
    assert not [v for v in found if v.startswith(("report", "presets"))]


def test_a_plugins_commands_are_added_and_bad_ones_skipped(caplog):
    def extra(state):
        return [
            {"value": "mine", "label": "Mine", "group": "Project", "click": "x"},
            {"value": "no-label", "group": "Project", "click": "x"},
            {
                "value": "two",
                "label": "Two",
                "group": "P",
                "click": "x",
                "set": ["a", "b", 1],
            },
            {"value": "none", "label": "None", "group": "P"},
            {"value": "mine", "label": "Again", "group": "P", "click": "y"},
            {"value": "bad-set", "label": "Bad", "group": "P", "set": ["a"]},
            {"value": "bad-run", "label": "Bad", "group": "P", "run": "not callable"},
            "not a mapping",
        ]

    cockpit, state = _cockpit()
    found = cmd.checked(cockpit, extra(state))
    assert [c["value"] for c in found] == ["mine"]
    assert caplog.text.count("palette: skipped") == 7


def test_the_palette_takes_a_projects_commands():
    plugin = palette.plugin(
        commands=lambda state: [
            {"value": "p", "label": "P", "group": "Project", "click": "x"}
        ]
    )
    _, state = _cockpit()
    assert plugin.commands(state) == [
        {"value": "p", "label": "P", "group": "Project", "click": "x"}
    ]
    assert palette.plugin().commands(state) == []
    with pytest.raises(TypeError):
        palette.plugin(commands="not callable")


def test_entries_drop_the_functions_and_group_the_list():
    found = [
        {
            "value": "page:a",
            "label": "A",
            "group": "Pages",
            "set": ["ck-url", "pathname", "/a"],
        },
        {
            "value": "load",
            "label": "Load",
            "group": "Presets",
            "run": lambda s: (s, ""),
        },
        {
            "value": "page:b",
            "label": "B",
            "group": "Pages",
            "set": ["ck-url", "pathname", "/b"],
        },
    ]
    entries = cmd.entries(found)
    assert entries[1] == {
        "value": "load",
        "label": "Load",
        "group": "Presets",
        "run": True,
    }
    assert cmd.data(found) == [
        {
            "group": "Pages",
            "items": [
                {"value": "page:a", "label": "A"},
                {"value": "page:b", "label": "B"},
            ],
        },
        {"group": "Presets", "items": [{"value": "load", "label": "Load"}]},
    ]


def test_run_calls_the_chosen_commands_function():
    cockpit, state = _cockpit()
    held = []

    def extra(state):
        return [
            {
                "value": "go",
                "label": "Go",
                "group": "P",
                "run": lambda s: (held.append(s) or {"v": 1}, "done"),
            }
        ]

    plugin = palette.plugin(commands=extra)
    cockpit = Cockpit(
        cockpit.backends,
        cockpit.start,
        cockpit.options.__class__(**{**cockpit.options.__dict__, "palette": plugin}),
    )
    assert cmd.run(cockpit, state, "/", "go") == ({"v": 1}, "done", None)
    assert held == [state]
    assert cmd.run(cockpit, state, "/", "gone") == (None, "No command gone.", None)
    # a run that fails is a note, never an error
    failing = palette.plugin(
        commands=lambda s: [
            {"value": "f", "label": "F", "group": "P", "run": lambda s: 1 / 0}
        ]
    )
    cockpit = Cockpit(
        cockpit.backends,
        cockpit.start,
        cockpit.options.__class__(**{**cockpit.options.__dict__, "palette": failing}),
    )
    state_out, note, _ = cmd.run(cockpit, state, "/", "f")
    assert state_out is None and "ZeroDivisionError" in note


def test_the_presets_plugin_offers_its_presets_and_loads_one():
    store = presets.MemoryStore()
    cockpit, state = _cockpit(presets=presets.plugin(store))
    chosen, _ = actions.save(store, state, cockpit.backends, "calm")
    found = _by_value(cmd.commands(cockpit, state, "/"))
    assert found["presets:open"]["click"] == "ck-presets"
    load = [c for v, c in found.items() if v.startswith("presets:load:")]
    assert [c["value"] for c in load] == ["presets:load:" + chosen]
    assert load[0]["label"].startswith("Load preset: ") and "calm" in load[0]["label"]
    new, note, landing = cmd.run(cockpit, None, "/", load[0]["value"])
    assert new == actions.load(store, chosen)[0] and note.startswith("Loaded: ")
    assert landing is None  # a preset saved in the dialog names no page


def test_a_preset_with_a_landing_lands_from_the_palette():
    store = presets.MemoryStore()
    cockpit, state = _cockpit(presets=presets.plugin(store))
    tile = next(n["id"] for n in state["nodes"] if "view" in n)
    store._presets[("", "calm")] = write_preset(
        state, cockpit.backends, group="", name="calm", page="detail", focus=tile
    )
    _, _, landing = cmd.run(
        cockpit, None, "/", "presets:load:" + actions.value("", "calm")
    )
    assert landing == {"page": "/detail", "focus": tile}


def test_the_report_plugin_offers_its_dialog():
    pytest.importorskip("dash_reportbuilder")
    from dash_cockpit import report

    cockpit, state = _cockpit(report=report.plugin())
    found = _by_value(cmd.commands(cockpit, state, "/"))
    assert found["report:open"]["click"] == "ck-report"
