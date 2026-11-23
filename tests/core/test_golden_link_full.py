"""The full golden link of v1: every key a v1 link may hold, read back unchanged (H1, 2026-11-23).

Optional keys may be added under v1 if older readers can ignore them; this fixture
freezes what v1 holds today. Never regenerate it: a change needs a new ``v`` and a
reader for this one.
"""

import json
from pathlib import Path

from dash_cockpit.core import saved

GOLDEN = Path(__file__).parent / "golden"
TOKEN = (GOLDEN / "link_v1_full.txt").read_text().strip()
EXPECTED = json.loads((GOLDEN / "link_v1_full.json").read_text())


def test_the_full_golden_link_reads_back_unchanged():
    found, page, notes = saved.decode_link("?s=" + TOKEN)
    assert notes == []
    assert page == "walk-1"
    assert found == {
        "v": 1,
        "nodes": EXPECTED["nodes"],
        "layout": EXPECTED["layout"],
    }


def test_the_full_golden_link_holds_every_v1_key():
    found, _, _ = saved.decode_link("?s=" + TOKEN)
    group, tile = found["nodes"][0], found["nodes"][1]
    assert group["layout"] == "two_columns"
    assert group["values"]["compare"] == "walk-3"  # a ref value: a group node's id
    assert group["values"]["filters"]["window"] == {"from": 1, "to": 12}  # a json value
    assert (tile["span"], tile["area"], tile["pos"]) == ("full", "main", [0, 0, 6, 4])
    assert found["layout"] == {"walk-2": [0, 0, 6, 4]}


def test_the_writer_writes_the_full_golden_token():
    assert saved.encode_token(EXPECTED, compress=False) == TOKEN
