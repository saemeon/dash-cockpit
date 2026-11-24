"""The plug-in protocol: ``head``, ``header``, ``dialogs`` and ``register`` of each plug-in ``build`` takes, called once, in place."""

import pytest
from dash import Input, Output, html
from shell_helpers import key_of, to_json

import dash_cockpit
from dash_cockpit.shell.context import Cockpit

BACKEND = {
    "id": "b",
    "title": "B",
    "groups": {"g": {"label": "G"}},
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


class Probe:
    """A plug-in made by a project: one header button, one dialog, one callback."""

    def __init__(self) -> None:
        self.cockpits: list = []

    def head(self) -> str:
        return "<style>.probe { color: red; }</style>"

    def header(self) -> list:
        return [html.Button("Probe", id="probe-button")]

    def dialogs(self) -> list:
        return [html.Div(id="probe-dialog")]

    def register(self, app, cockpit) -> None:
        self.cockpits.append(cockpit)

        @app.callback(
            Output("probe-dialog", "children"), Input("probe-button", "n_clicks")
        )
        def probe(n):
            return str(n)


def _ids(app) -> list:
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

    walk(to_json(app.layout))
    return found


def test_a_plugin_has_its_head_header_dialogs_and_callbacks():
    probe = Probe()
    app = dash_cockpit.build(BACKEND, title="T", presets=probe)
    assert ".probe { color: red; }" in app.index_string
    ids = _ids(app)
    # the button in the header, beside the shell's own actions; the dialog at the root
    assert ids.index("probe-button") < ids.index("ck-sparse")
    assert "probe-dialog" in ids
    assert key_of(app, "probe-dialog.children")
    # registered once, with the cockpit's context
    assert len(probe.cockpits) == 1 and isinstance(probe.cockpits[0], Cockpit)
    assert set(probe.cockpits[0].backends) == {"b"}


@pytest.mark.parametrize("keyword", ["grid", "report", "presets", "palette"])
def test_build_refuses_what_is_not_a_plugin(keyword):
    with pytest.raises(ValueError, match=f"{keyword} is a plug-in"):
        dash_cockpit.build(BACKEND, title="T", **{keyword: object()})


def test_without_report_there_is_no_report_button():
    ids = _ids(dash_cockpit.build(BACKEND, title="T"))
    assert "ck-report" not in ids and "ck-report-modal" not in ids


def test_the_report_plugin_adds_its_button_and_dialog():
    report = pytest.importorskip(
        "dash_cockpit.report", reason="dash-reportbuilder not installed (extra report)"
    )
    ids = _ids(dash_cockpit.build(BACKEND, title="T", report=report.plugin()))
    assert {"ck-report", "ck-report-modal", "ck-report-file"} <= set(ids)
