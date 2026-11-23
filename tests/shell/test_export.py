"""The tile download: a table that cannot be written as CSV is skipped with a log entry."""

import logging

from dash_cockpit.core.backend import as_backend
from dash_cockpit.shell import export


def _backend(elements: list) -> dict:
    backend = as_backend(
        {
            "id": "b",
            "title": "B",
            "groups": {"g": {"label": "G", "controls": []}},
            "views": {"v": {"label": "V", "run": lambda values, context: elements}},
        }
    )
    return {"b": backend}


STATE = {
    "v": 1,
    "nodes": [
        {"id": "b-1", "backend": "b", "group": "g", "values": {}},
        {"id": "b-2", "backend": "b", "view": "v", "parent": "b-1", "values": {}},
    ],
}


def test_a_malformed_table_is_skipped_and_logged(caplog):
    good = {"kind": "table", "id": "good", "data": {"columns": ["a"], "rows": [[1]]}}
    bad_rows = {
        "kind": "table",
        "id": "rows",
        "data": {"columns": ["a"], "rows": [1, 2]},
    }
    bad_columns = {"kind": "table", "id": "cols", "data": {"columns": 5, "rows": []}}
    backends = _backend([bad_rows, good, bad_columns])
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        found = export.files(STATE, "b-2", backends, {})
    assert list(found) == ["v-b-2-good.csv"]
    assert found["v-b-2-good.csv"].decode().splitlines() == ["a", "1"]
    assert "rows" in caplog.text and "cols" in caplog.text
