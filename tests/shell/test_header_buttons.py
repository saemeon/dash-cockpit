"""The header's plug-in buttons on a narrow window: an icon with a tooltip, never a word cut off."""

import json

import pytest
from shell_helpers import to_json

import dash_cockpit
from dash_cockpit import palette, presets
from dash_cockpit.shell import plugins, style

BACKEND = {
    "id": "b",
    "title": "B",
    "groups": {"g": {"label": "G"}},
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def _find(tree: object, wanted: str) -> dict:
    """Return the component of an id in a layout."""
    found: list = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            if node.get("props", {}).get("id") == wanted:
                found.append(node)
            for value in node.get("props", node).values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(to_json(tree))
    return found[0]


def test_a_header_button_keeps_its_label_in_a_span_the_css_hides():
    drawn = json.dumps(
        to_json(plugins.header_button("Report", "report", id="x", kbd="Ctrl K"))
    )
    # its name for screen readers and its tooltip stay when the label is hidden
    assert '"aria-label": "Report"' in drawn and '"title": "Report"' in drawn
    assert '"className": "ck-label"' in drawn and "ck-ico-report" in drawn
    assert drawn.count("ck-label") == 2  # the label and the key


def test_the_css_hides_the_labels_on_a_narrow_header_and_never_shrinks_a_button():
    css = style.STYLE
    assert ".ck-header-actions { container-type: inline-size;" in css
    assert ".ck-header-actions > * { flex-shrink: 0; }" in css
    # right-aligned by a margin: an overflow stays reachable by the scroll bar
    assert ".ck-header-actions > :first-child { margin-left: auto; }" in css
    assert (
        f"@container (max-width: {style.HEADER_COMPACT}) {{ .ck-hbtn .ck-label {{ display: none; }} }}"
        in css
    )
    for name in ("report", "presets", "commands"):
        assert f".ck-ico-{name} " in style.ICONS


def test_the_plugins_header_buttons_are_header_buttons():
    found = [
        presets.plugin(presets.MemoryStore()).header()[0],
        palette.plugin().header()[0],
    ]
    report = pytest.importorskip(
        "dash_cockpit.report", reason="dash-reportbuilder not installed (extra report)"
    )
    found.append(report.plugin().header()[0])
    for button in found:
        drawn = json.dumps(to_json(button))
        assert "ck-hbtn" in drawn and "ck-label" in drawn and "aria-label" in drawn


def test_the_header_actions_are_a_container():
    app = dash_cockpit.build(BACKEND, title="T", palette=palette.plugin())
    actions = _find(app.layout, "ck-header-actions")
    assert "ck-header-actions" in actions["props"]["className"]
