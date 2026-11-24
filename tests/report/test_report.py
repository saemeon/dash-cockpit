"""Reports of the example: the recipe (golden), the elements, and the files they give (Word, PowerPoint, HTML)."""

import base64
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip(
    "dash_reportbuilder", reason="dash-reportbuilder not installed (extra report)"
)

from dash_cockpit import report
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.saved import encode_token
from dash_cockpit.core.state import start_state

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "random_walk"
GOLDEN = Path(__file__).resolve().parent / "golden" / "two_series_recipe_v1.json"
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)
CREATED = "2026-11-13T10:00:00Z"


def load_example(name: str) -> object:
    """Return a module of the example, imported by path (the example is not a package)."""
    sys.path.insert(0, str(EXAMPLE))
    try:
        spec = importlib.util.spec_from_file_location(
            f"random_walk_report_{name}", EXAMPLE / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EXAMPLE))
    return module


@pytest.fixture(scope="module")
def backend():
    return as_backend(load_example("backend").BACKEND)


@pytest.fixture(scope="module")
def backends(backend):
    return {"walk": backend}


@pytest.fixture(scope="module")
def two_series():
    return load_example("two_series").START


@pytest.fixture(scope="module")
def default_recipe(backends):
    return report.recipe(
        start_state(backends), backends, title="Random walk", created=CREATED
    )


@pytest.fixture
def no_kaleido(monkeypatch):
    from dash_reportbuilder import figures

    monkeypatch.setattr(
        figures, "to_png", lambda *a, **k: (None, "kaleido is not installed")
    )


def _docx(data: bytes):
    import docx

    return docx.Document(io.BytesIO(data))


def _headings(doc) -> list[str]:
    return [
        p.text for p in doc.paragraphs if p.style.name.startswith(("Heading", "Title"))
    ]


# ---------------------------------------------------------------- recipe


def test_the_recipe_of_a_page_is_golden(backends, two_series):
    found = report.recipe(
        two_series, backends, page="walk-1", title="Two series", created=CREATED
    )
    assert found == json.loads(GOLDEN.read_text())


def test_the_golden_recipe_reads_back(backends):
    found, notes = report.read(GOLDEN.read_text())
    assert notes == []
    assert found["order"] == ["walk-2", "walk-6", "walk-4", "walk-7", "walk-5"]
    assert report.read(GOLDEN.read_bytes())[0] == found
    assert report.read(encode_token(json.loads(GOLDEN.read_text())))[0] == found


def test_tiles_of_a_page_in_reading_order(two_series):
    assert report.tiles(two_series, "walk-1") == [
        "walk-2",
        "walk-6",
        "walk-4",
        "walk-7",
        "walk-5",
    ]
    assert report.tiles(two_series) == [
        "walk-2",
        "walk-6",
        "walk-4",
        "walk-7",
        "walk-5",
    ]


@pytest.mark.parametrize(
    "source",
    [
        "not json {",
        "{}",
        '{"v": 2, "kind": "recipe"}',
        "!!",
        b"\xff" * 10,
        "x" * 20_000,
    ],
)
def test_what_is_not_a_recipe_reads_as_none(source):
    found, notes = report.read(source)
    assert found is None and notes


def test_a_recipe_over_the_limit_is_refused():
    found, notes = report.read("{" + " " * (report.MAX_JSON + 1) + "}")
    assert found is None and "too large" in notes[0]


def test_build_report_refuses_what_it_cannot_read(backends):
    with pytest.raises(ValueError, match="not a recipe"):
        report.build_report({"v": 1}, backends)
    with pytest.raises(ValueError, match="unknown format"):
        report.build_report({}, backends, fmt="odt")


def test_unknown_tiles_in_a_recipe_are_dropped_with_a_note(default_recipe):
    found, notes = report.read({**default_recipe, "order": ["walk-2", "nope-1"]})
    assert found["order"] == ["walk-2"] and notes


# ---------------------------------------------------------------- elements


def test_elements_heading_then_the_export_elements(default_recipe, backends):
    items, notes = report.elements(default_recipe, backends)
    kinds = [type(i).__name__ for i in items]
    # each tile: its heading, its view's description; each element its info under it
    assert kinds == [
        "HeadingElement", "ParagraphElement", "FigureElement", "ParagraphElement",
        "HeadingElement", "ParagraphElement", "FigureElement", "ParagraphElement",
        "HeadingElement", "ParagraphElement", "TableElement", "ParagraphElement",
        "ParagraphElement",
    ]  # fmt: skip
    assert notes == []
    assert items[1].text.startswith("The level over time")
    assert items[3].text == "One point per month. The level starts at 100."
    table = items[10]
    assert table.headers == ["measure", "value"] and all(
        isinstance(c, str) for row in table.rows for c in row
    )


def test_a_failing_tile_is_a_note_at_the_end(backends, default_recipe):
    state = json.loads(json.dumps(default_recipe["state"]))
    state["nodes"].append(
        {"id": "walk-9", "backend": "walk", "view": "gone", "values": {}}
    )
    recipe = {**default_recipe, "order": ["walk-9", "walk-4"], "state": state}
    items, notes = report.elements(report.read(recipe)[0], backends)
    assert [type(i).__name__ for i in items] == [
        "HeadingElement",
        "ParagraphElement",
        "TableElement",
        "ParagraphElement",
        "ParagraphElement",
    ]
    assert len(notes) == 1 and notes[0].startswith("gone: Not available")
    doc = _docx(report.build_report(recipe, backends, fmt="docx"))
    assert _headings(doc)[-1] == "Notes"
    assert doc.paragraphs[-1].text == notes[0]


def test_a_renderer_draws_the_figure_in_house_style(no_kaleido):
    drawn = []

    def house(table: dict, title: str) -> bytes:
        drawn.append((len(table["rows"]), title))
        return TINY_PNG

    figure = {
        "kind": "figure",
        "data": {"data": [], "layout": {}},
        "title": "T",
        "table": {"columns": ["x"], "rows": [[1]]},
        "export_kind": "house",
    }
    styled = {
        "id": "styled",
        "title": "Styled",
        "views": {"one": {"label": "One", "run": lambda v, c: [figure]}},
    }
    found = report.recipe(
        {
            "v": 1,
            "nodes": [
                {"id": "styled-1", "backend": "styled", "view": "one", "values": {}}
            ],
        },
        styled,
        created=CREATED,
    )
    doc = _docx(
        report.build_report(
            found, styled, fmt="docx", renderers={"house": ("png", house)}
        )
    )
    assert drawn == [(1, "T")]
    assert len(doc.inline_shapes) == 1


# ---------------------------------------------------------------- files


def test_a_word_report_of_the_example(backends, default_recipe, kaleido_retry):
    pytest.importorskip("kaleido")
    items, _ = report.elements(default_recipe, backends)
    figures = sum(type(i).__name__ == "FigureElement" for i in items)
    # the backend as a plain mapping, as a script passes it
    doc = _docx(
        report.build_report(default_recipe, load_example("backend").BACKEND, fmt="docx")
    )
    assert figures == 2
    assert len(doc.inline_shapes) == figures
    assert len(doc.tables) == 1
    assert _headings(doc) == [
        "Random walk",
        "Level",
        "Growth",
        "Month-on-month growth",
        "Summary",
    ]


def test_a_powerpoint_report_of_the_example(backends, default_recipe, kaleido_retry):
    pytest.importorskip("pptx")
    pytest.importorskip("kaleido")
    from pptx import Presentation

    prs = Presentation(
        io.BytesIO(report.build_report(default_recipe, backends, fmt="pptx"))
    )
    shapes = [s for slide in prs.slides for s in slide.shapes]
    assert sum(s.shape_type == 13 for s in shapes) == 2  # 13: a picture
    assert sum(s.has_table for s in shapes) == 1


def test_an_html_report_without_kaleido_embeds_the_figures(
    backends, default_recipe, no_kaleido
):
    page = report.build_report(default_recipe, backends, fmt="html").decode()
    assert page.count('class="plotly-graph-div"') == 2
    assert "<table>" in page and "<h1>Random walk</h1>" in page


def test_formats_lists_what_is_installed():
    found = report.formats()
    assert "html" in found and set(found) <= set(report.FORMATS)


def test_a_recipe_over_two_pages_gets_page_headings(backends):
    state = {"v": 1, "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "title": "First", "values": {}},
        {"id": "walk-2", "backend": "walk", "view": "summary", "parent": "walk-1", "values": {}},
        {"id": "walk-3", "backend": "walk", "group": "series", "title": "Second", "values": {"seed": 2}},
        {"id": "walk-4", "backend": "walk", "view": "summary", "parent": "walk-3", "values": {}},
    ]}  # fmt: skip
    items, _ = report.elements(
        report.recipe(state, backends, created=CREATED), backends
    )
    headings = [
        (i.level, i.text) for i in items if type(i).__name__ == "HeadingElement"
    ]
    assert headings == [(1, "First"), (2, "Summary"), (1, "Second"), (2, "Summary")]


def _custom_backend() -> dict:
    def run(values: dict, context: dict) -> list:
        chips = {
            "kind": "chips",
            "id": "binds",
            "data": {"items": []},
            "title": "Binds",
            "table": {"columns": ["id", "share"], "rows": [["a", 0.5]]},
        }
        return [chips, {"kind": "meter", "id": "plaus", "data": {"value": 1.9}}]

    return {
        "id": "custom",
        "title": "Custom",
        "views": {"v": {"label": "Custom", "run": run}},
    }


def test_a_custom_kind_is_written_as_its_table_or_by_its_mapping():
    backends = report.as_backends(_custom_backend())
    recipe = report.recipe(start_state(backends), backends, created=CREATED)
    items, notes = report.elements(recipe, backends)
    assert [type(i).__name__ for i in items] == ["HeadingElement", "TableElement"]
    assert items[1].headers == ["id", "share"] and items[1].rows == [["a", "0.5"]]
    assert notes == ["Custom: an element of kind 'meter' without a table skipped"]
    from dash_reportbuilder import ParagraphElement

    kinds = {
        "meter": lambda element: [ParagraphElement(f"{element['data']['value']} sigma")]
    }
    items, notes = report.elements(recipe, backends, kinds=kinds)
    assert [type(i).__name__ for i in items] == [
        "HeadingElement",
        "TableElement",
        "ParagraphElement",
    ] and notes == []
    # a mapping that fails: a note, the report goes on
    items, notes = report.elements(
        recipe, backends, kinds={"meter": lambda element: 1 / 0}
    )
    assert len(items) == 2 and notes == ["Custom: a meter could not be written"]
    assert report.build_report(recipe, backends, fmt="html", kinds=kinds)


def test_a_report_prepares_each_group_once():
    calls = []

    def prepare(values: dict, context: dict) -> int:
        calls.append(values["n"])
        return values["n"] * 2

    def run(values: dict, context: dict) -> list:
        return [{"kind": "text", "data": f"shared {context['shared']}"}]

    backends = report.as_backends(
        {"id": "p", "title": "P", "groups": {"g": {"label": "G", "controls": [{"key": "n", "label": "N", "kind": "number", "default": 3, "step": 1}], "prepare": prepare}},
         "views": {k: {"label": k, "run": run} for k in ("a", "b", "c", "d")}}
    )  # fmt: skip
    recipe = report.recipe(start_state(backends), backends, created=CREATED)
    items, notes = report.elements(recipe, backends)
    assert calls == [3] and notes == []
    assert [i.text for i in items if type(i).__name__ == "ParagraphElement"] == [
        "shared 6"
    ] * 4


def test_a_container_is_written_in_order():
    def run(values: dict, context: dict) -> list:
        table = {"kind": "table", "data": {"columns": ["a"], "rows": [[1]]}}
        return [
            {
                "kind": "columns",
                "data": [
                    [{"kind": "text", "data": "left"}],
                    [table, {"kind": "text", "data": "right"}],
                ],
            }
        ]

    backends = report.as_backends(
        {"id": "k", "title": "K", "views": {"v": {"label": "V", "run": run}}}
    )
    items, notes = report.elements(
        report.recipe(start_state(backends), backends, created=CREATED), backends
    )
    assert [type(i).__name__ for i in items] == [
        "HeadingElement",
        "ParagraphElement",
        "TableElement",
        "ParagraphElement",
    ] and notes == []
    assert [i.text for i in items if type(i).__name__ == "ParagraphElement"] == [
        "left",
        "right",
    ]
