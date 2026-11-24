"""Smoke test: every name in every ``__all__`` imports and is defined."""

import importlib

import pytest

PACKAGES = [
    "dash_cockpit",
    "dash_cockpit.core",
    "dash_cockpit.kit",
    "dash_cockpit.shell",
    "dash_cockpit.grid",
    "dash_cockpit.palette",
    "dash_cockpit.presets",
    "dash_cockpit.story",
]
# a name that needs an extra: skipped, with the reason, when the extra is missing
EXTRAS = {"build_report": "dash_reportbuilder"}


def _public_names() -> list[tuple[str, str]]:
    return [
        (package, name)
        for package in PACKAGES
        for name in importlib.import_module(package).__all__
    ]


def test_every_package_has_names():
    for package in PACKAGES:
        assert importlib.import_module(package).__all__, package


@pytest.mark.parametrize(
    ("package", "name"), _public_names(), ids=lambda v: v.replace("dash_cockpit", "ck")
)
def test_a_public_name_imports(package, name):
    if name in EXTRAS:
        pytest.importorskip(
            EXTRAS[name], reason=f"{name} needs {EXTRAS[name]}, not installed"
        )
    module = importlib.import_module(package)
    assert getattr(module, name) is not None
    namespace: dict = {}
    exec(f"from {package} import {name}", namespace)
    assert namespace[name] is getattr(module, name)
