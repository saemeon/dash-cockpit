"""Stories: steps, tiles drawn by their view, the HTML file and the Dash page."""

import json
import re
import subprocess
import sys

import pytest

from dash_cockpit.core.backend import as_backend
from dash_cockpit.story import core
from dash_cockpit.story.core import Step, Tile
from dash_cockpit.story.html import to_html

FIGURE = {"data": [{"type": "bar", "x": [1, 2], "y": ["a", "b"]}], "layout": {}}


def _run(values, context):
    return [
        {"kind": "text", "data": f"scale={values['scale']} colour={values['colour']}"}
    ]


BACKEND = {
    "id": "demo",
    "title": "Demo",
    "groups": {
        "shared": {
            "label": "Shared",
            "controls": [
                {
                    "key": "scale",
                    "label": "Scale",
                    "kind": "number",
                    "default": 1,
                    "min": 0,
                    "max": 10,
                }
            ],
        }
    },
    "views": {
        "show": {
            "label": "Show",
            "run": _run,
            "controls": [
                {
                    "key": "colour",
                    "label": "Colour",
                    "kind": "select",
                    "options": ["red", "blue"],
                    "default": "red",
                }
            ],
        }
    },
}


def _backends():
    return {"demo": as_backend(BACKEND)}


# ------------------------------------------------------------ steps


def test_a_step_needs_a_figure_or_a_tile_not_both():
    with pytest.raises(ValueError, match="figure or a tile"):
        core.check([Step("a")])
    with pytest.raises(ValueError, match="figure or a tile"):
        core.check([Step("a", figure=FIGURE, tile=Tile("demo", "show"))])


def test_check_refuses_an_unknown_mode_no_steps_and_repeated_anchors():
    with pytest.raises(ValueError, match="mode"):
        core.check([Step("a", figure=FIGURE)], "slides")
    with pytest.raises(ValueError, match="at least one"):
        core.check([])
    with pytest.raises(ValueError, match="anchor"):
        core.check(
            [Step("a", figure=FIGURE, anchor="x"), Step("b", figure=FIGURE, anchor="x")]
        )
    with pytest.raises(ValueError, match="anchor"):
        core.check([Step("a", figure=FIGURE, anchor="no spaces")])


def test_anchors_default_to_the_step_number_from_one():
    steps = [Step("a", figure=FIGURE), Step("b", figure=FIGURE, anchor="covid")]
    assert [core.anchor(s, i) for i, s in enumerate(steps)] == ["step-1", "covid"]


def test_paragraphs_split_at_blank_lines():
    assert core.paragraphs("one\nline\n\n  two \n   \nthree") == [
        "one\nline",
        "two",
        "three",
    ]


def test_figure_dict_takes_objects_with_to_plotly_json_and_arrays():
    class Array:
        def tolist(self):
            return [1, 2]

    class Figure:
        def to_plotly_json(self):
            return {"data": [{"x": Array()}], "layout": {}}

    assert core.figure_dict(Figure()) == {"data": [{"x": [1, 2]}], "layout": {}}
    with pytest.raises(ValueError):
        core.figure_dict("not a figure")


# ------------------------------------------------------------ tiles


def test_a_tile_splits_its_values_between_group_and_view():
    state = core.state_of(
        Tile("demo", "show", {"scale": 3, "colour": "blue"}), _backends()
    )
    group, tile = state["nodes"]
    assert group["group"] == "shared" and group["values"] == {"scale": 3}
    assert tile["parent"] == "group" and tile["values"] == {"colour": "blue"}


def test_a_tile_step_runs_its_view_with_its_values_and_the_defaults():
    found = core.elements(
        Step("a", tile=Tile("demo", "show", {"colour": "blue"})), _backends()
    )
    assert found == [{"kind": "text", "data": "scale=1 colour=blue"}]


def test_a_tile_of_an_unknown_backend_gives_a_note():
    found = core.elements(Step("a", tile=Tile("nope", "show")), _backends())
    assert found == [{"kind": "note", "data": "Not available: backend 'nope'."}]


def test_the_keyframe_is_the_first_figure_also_inside_containers():
    inner = {"kind": "figure", "data": FIGURE}
    found = [{"kind": "text", "data": "x"}, {"kind": "stack", "data": [[inner]]}]
    assert core.keyframe(found) == FIGURE
    assert core.keyframe([{"kind": "text", "data": "x"}]) is None


# ------------------------------------------------------------ the HTML file


def _part(page: str, cls: str) -> object:
    found = re.search(
        rf'<script type="application/json" class="{cls}">(.*?)</script>', page
    )
    assert found, cls
    return json.loads(found.group(1))


def test_the_html_file_holds_steps_panels_and_keyframes(tmp_path):
    steps = [
        Step("First <b>", "one\n\ntwo", figure=FIGURE),
        Step("Second", tile=Tile("demo", "show", {"scale": 2})),
    ]
    path = tmp_path / "story.html"
    page = to_html(steps, path, backends=BACKEND, title="T & T", mode="morph")
    assert path.read_text(encoding="utf-8") == page
    assert "<title>T &amp; T</title>" in page
    assert "<h2>First &lt;b&gt;</h2><p>one</p><p>two</p>" in page
    assert page.count('class="ck-story-step"') == 2
    assert page.count('class="ck-story-panel"') == 2
    assert 'data-mode="morph"' in page
    assert (
        "scale=2.0 colour=red" in page
    )  # the tile ran (a number control gives a float)
    assert _part(page, "ck-story-frames") == [FIGURE, None]
    assert _part(page, "ck-story-figures") == [FIGURE]
    assert re.search(r"cdn\.plot\.ly/plotly-[\d.]+\.min\.js", page)


def test_text_that_closes_a_script_cannot_break_out_of_the_json():
    figure = {"data": [], "layout": {"title": {"text": "</script><script>alert(1)"}}}
    page = to_html([Step("a", figure=figure)], title="x")
    assert "</script><script>alert(1)" not in page
    assert _part(page, "ck-story-frames")[0] == figure


def test_inline_plotly_makes_a_file_that_needs_no_internet():
    page = to_html([Step("a", figure=FIGURE)], plotly="inline")
    assert 'src="https://cdn.plot.ly' not in page and len(page) > 1_000_000
    with pytest.raises(ValueError, match="cdn"):
        to_html([Step("a", figure=FIGURE)], plotly="web")


def test_the_mode_switch_can_be_left_out():
    assert 'class="ck-story-mode"' in to_html([Step("a", figure=FIGURE)])
    assert 'class="ck-story-mode"' not in to_html(
        [Step("a", figure=FIGURE)], switch=False
    )


def test_the_core_and_the_html_file_import_no_dash():
    code = (
        "import sys; from dash_cockpit.story import Step, to_html; "
        "to_html([Step('a', figure={'data': [], 'layout': {}})]); "
        "print(','.join(m for m in ('dash', 'dash_mantine_components') if m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip().splitlines()[-1:] in ([], [""])


# ------------------------------------------------------------ the Dash page


def test_the_page_draws_one_panel_per_step_and_links_tiles_to_the_cockpit():
    from dash_cockpit.story.page import app

    steps = [
        Step("a", figure=FIGURE),
        Step("b", tile=Tile("demo", "show", {"colour": "blue"})),
    ]
    dash_app = app(steps, backends=BACKEND, title="Demo", cockpit="/cockpit")
    layout = json.dumps(
        dash_app.layout.to_plotly_json(), default=lambda o: o.to_plotly_json()
    )
    assert layout.count('"ck-story-panel"') == 2
    assert layout.count('"ck-story-step"') == 2
    links = re.findall(r'"href": "(/cockpit\?s=[^"]+)"', layout)
    assert len(links) == 1  # only the tile step links to the cockpit
    from dash_cockpit.core.saved import decode_link

    state, _, notes = decode_link(links[0].removeprefix("/cockpit"))
    assert notes == [] and state["nodes"][-1]["values"]["colour"] == "blue"
    page = dash_app.server.test_client().get("/").get_data(as_text=True)
    assert "ck-story-page" in page and "IntersectionObserver" in page
