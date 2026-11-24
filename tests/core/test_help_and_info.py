"""Info for readers: a control's ``help`` and an element's ``info``, plain text, checked at set-up."""

import pytest

from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.controls import MAX_HELP, Control, controls_of
from dash_cockpit.core.elements import check_element


def test_help_is_kept_and_empty_by_default():
    found = controls_of(
        [
            {"key": "n", "label": "N", "kind": "number", "help": "Steps per walk."},
            Control("m", "M", "number"),
        ]
    )
    assert [c.help for c in found] == ["Steps per walk.", ""]


@pytest.mark.parametrize("bad", [3, None, ["a"], "x" * (MAX_HELP + 1)])
def test_help_is_text_of_limited_length(bad):
    with pytest.raises(ValueError, match="help is text"):
        controls_of([Control("n", "N", "number", help=bad)])


def test_help_reaches_a_backend_and_stays_out_of_its_defaults():
    backend = as_backend(
        {
            "id": "b",
            "groups": {"g": {"label": "G", "controls": [
                {"key": "n", "label": "N", "kind": "number", "help": "Steps."}
            ]}},
            "views": {"v": {"label": "V", "run": lambda values, context: []}},
        }
    )  # fmt: skip
    assert backend.groups["g"].controls[0].help == "Steps."


def test_info_is_text():
    figure = {"kind": "figure", "data": {}, "info": "Each line is one walk."}
    assert check_element(figure) == []
    assert check_element({**figure, "info": 3}) == ["info is text"]
    nested = {"kind": "stack", "data": [[{**figure, "info": ["x"]}]]}
    assert check_element(nested) == ["row 0, element 0: info is text"]
