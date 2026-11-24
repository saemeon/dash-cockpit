"""Info for readers in stories: an element's info as text under it, in the HTML file and on the Dash page."""

import json

from dash_cockpit.story.core import Step, Tile
from dash_cockpit.story.html import _Figures, element_html, to_html


def _run(values, context):
    return [{"kind": "text", "data": "42", "info": "Six <times> seven."}]


BACKEND = {"id": "s", "views": {"v": {"label": "V", "run": _run}}}


def test_info_is_escaped_text_under_the_element_in_the_file():
    element = {"kind": "text", "data": "x", "caption": "c", "info": "a < b"}
    assert element_html(element, _Figures()) == (
        '<p>x</p><p class="ck-story-note">c</p><p class="ck-story-info">a &lt; b</p>'
    )
    page = to_html([Step("a", tile=Tile("s", "v"))], backends=BACKEND)
    assert '<p class="ck-story-info">Six &lt;times&gt; seven.</p>' in page


def test_info_is_text_under_the_element_on_the_page():
    from dash_cockpit.story.page import layout

    tree = layout([Step("a", tile=Tile("s", "v"))], backends=BACKEND)
    found = json.dumps(tree.to_plotly_json(), default=lambda o: o.to_plotly_json())
    assert '"children": "Six <times> seven.", "className": "ck-info"' in found
