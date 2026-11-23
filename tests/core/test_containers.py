"""Container elements: ``columns`` and ``stack`` checked to a depth and flattened in order."""

from dash_cockpit.core.elements import MAX_NESTING, check_element, flatten, is_container


def _text(t):
    return {"kind": "text", "data": t}


COLUMNS = {
    "kind": "columns",
    "title": "Side by side",
    "caption": "below",
    "widths": [1, 2],
    "data": [
        [_text("a"), _text("b")],
        [
            {
                "kind": "stack",
                "data": [
                    [_text("c")],
                    [
                        {
                            "kind": "chips",
                            "data": {},
                            "table": {"columns": ["x"], "rows": [[1]]},
                        }
                    ],
                ],
            }
        ],
    ],
}


def test_a_container_is_checked_with_what_it_holds():
    assert check_element(COLUMNS, kinds=["chips"]) == []
    assert check_element(COLUMNS) == [
        "column 1, element 0: row 1, element 0: unknown element kind 'chips'"
    ]
    assert check_element({"kind": "columns", "data": [_text("a")]}) == [
        "a columns element's data is not a list of lists of elements"
    ]
    assert check_element({"kind": "columns", "data": [[], []], "widths": [1]}) == [
        "widths: a positive number per column"
    ]
    assert check_element({"kind": "columns", "data": [[]], "widths": [0]}) == [
        "widths: a positive number per column"
    ]
    assert check_element({"kind": "stack", "data": [[]], "widths": [1]}) == [
        "widths: a positive number per column"
    ]
    assert check_element(
        {"kind": "stack", "data": [[{"kind": "figure", "data": 3}]]}
    ) == [
        "row 0, element 0: a figure's data is not a dict (use json.loads(fig.to_json()))"
    ]


def test_nesting_is_limited():
    element = _text("deep")
    for _ in range(MAX_NESTING + 1):
        element = {"kind": "stack", "data": [[element]]}
    assert any(f"nested deeper than {MAX_NESTING}" in p for p in check_element(element))
    assert flatten([element]) == []


def test_a_project_kind_of_a_containers_name_replaces_it():
    mine = {"kind": "stack", "data": {"rows": []}}
    assert check_element(mine, kinds=["stack"]) == [] and not is_container(mine)
    assert not is_container({**COLUMNS}, kinds=["columns"])
    assert flatten([mine]) == [mine]


def test_flatten_keeps_the_order_column_by_column():
    found = flatten([_text("first"), COLUMNS, _text("last")])
    assert [e["data"] if e["kind"] != "chips" else "chips" for e in found] == [
        "first",
        "Side by side",
        "a",
        "b",
        "c",
        "chips",
        "below",
        "last",
    ]
    assert found[-2]["kind"] == "note"
