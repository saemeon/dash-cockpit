"""The example backend conforms: ``check_backend`` passes and every element is JSON."""

import importlib.util
import json
from pathlib import Path

import pytest

from dash_cockpit.core.backend import as_backend, check_backend, group_defaults
from dash_cockpit.core.controls import defaults
from dash_cockpit.core.elements import check_element

PATH = Path(__file__).resolve().parents[2] / "examples" / "random_walk" / "backend.py"


@pytest.fixture(scope="module")
def backend():
    spec = importlib.util.spec_from_file_location("random_walk_backend_check", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return as_backend(module.BACKEND)


def test_check_backend_passes(backend):
    assert check_backend(backend) == []


@pytest.mark.parametrize(
    "values",
    [
        {
            "seed": 7,
            "months": 240,
            "trend": -1.0,
            "noise": 5.0,
            "log": True,
            "bins": 60,
        },
        {"months": 12, "noise": 0.0, "bins": 5},
    ],
)
def test_every_element_is_json_at_other_values(backend, values):
    for key, view in backend.views.items():
        elements = view.run(
            {**group_defaults(backend), **defaults(view.controls), **values},
            {"node": "t"},
        )
        assert elements, key
        for element in elements:
            assert check_element(element) == [], key
            json.dumps(element, allow_nan=False)
