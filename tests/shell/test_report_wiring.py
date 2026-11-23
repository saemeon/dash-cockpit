"""The "Report" action through Dash's update endpoint: the dialog with the page's tiles, and a Word file downloaded server-side."""

import base64
import io

import pytest
from shell_helpers import dispatch, ids_in, item, key_of, load_example, to_json

pytest.importorskip(
    "dash_reportbuilder", reason="dash-reportbuilder not installed (extra report)"
)
pytest.importorskip("docx")


@pytest.fixture(scope="module")
def two():
    module = load_example("two_series")
    return module.app, module.START


def _open(app, state, pathname="/"):
    key = key_of(app, "..ck-report-modal.opened...ck-report-tiles.children")
    outputs = [
        item(i, p, out=True)
        for i, p in (
            ("ck-report-modal", "opened"),
            ("ck-report-tiles", "children"),
            ("ck-report-tiles", "value"),
            ("ck-report-title", "value"),
        )
    ]
    states = [item("ck-state", "data", state), item("ck-url", "pathname", pathname)]
    return dispatch(
        app,
        key,
        [item("ck-report", "n_clicks", 1)],
        states,
        outputs,
        ["ck-report.n_clicks"],
    )


def _build(app, state, chosen, fmt="docx", title="Two series"):
    key = key_of(app, "..ck-report-file.data")
    outputs = [
        item("ck-report-file", "data", out=True),
        item("ck-notes", "children", out=True),
        item("ck-report-modal", "opened", out=True),
    ]
    states = [
        item("ck-state", "data", state),
        item("ck-report-tiles", "value", chosen),
        item("ck-report-fmt", "value", fmt),
        item("ck-report-title", "value", title),
    ]
    return dispatch(
        app,
        key,
        [item("ck-report-go", "n_clicks", 1)],
        states,
        outputs,
        ["ck-report-go.n_clicks"],
    )


def test_the_header_offers_a_report(two):
    app, _ = two
    layout = to_json(app.layout)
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

    walk(layout)
    assert {"ck-report", "ck-report-modal", "ck-report-file", "ck-report-fmt"} <= set(
        found
    )
    assert (
        ids_in(layout, "resolved") == []
    )  # tiles are drawn by the page callback, not the layout


def test_the_dialog_checks_the_page_tiles(two):
    app, start = two
    response = _open(app, start)
    assert response["ck-report-modal"]["opened"] is True
    assert response["ck-report-tiles"]["value"] == [
        "walk-2",
        "walk-6",
        "walk-4",
        "walk-7",
        "walk-5",
    ]
    assert response["ck-report-title"]["value"] == "Seed 1"
    labels = [
        c["props"]["label"]
        for c in response["ck-report-tiles"]["children"]["props"]["children"]
    ]
    assert labels[0] == "Seed 1 › Level"  # noqa: RUF001 - the separator users see


def test_a_word_report_downloads(two, kaleido_retry):
    pytest.importorskip("kaleido")
    import docx

    app, start = two
    # chosen out of order: the report keeps the reading order
    response = _build(app, start, ["walk-7", "walk-2", "walk-6"])
    data = response["ck-report-file"]["data"]
    assert data["filename"] == "two-series.docx"
    assert response["ck-report-modal"]["opened"] is False
    doc = docx.Document(io.BytesIO(base64.b64decode(data["content"])))
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert headings == [
        "Two series",
        "Level",
        "Summary",
        "Growth",
        "Month-on-month growth",
    ]
    assert len(doc.inline_shapes) == 2
    assert len(doc.tables) == 1


def test_no_tile_chosen_is_a_note(two):
    app, start = two
    response = _build(app, start, [])
    assert response["ck-notes"]["children"] == "Report: no tile chosen."
    assert "ck-report-file" not in response
