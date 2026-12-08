"""Rules that hold on every supported Python, checked on the one the tests run on."""

import dataclasses
import importlib
import pkgutil
from types import MappingProxyType

import dash_cockpit


def _dataclasses() -> list[type]:
    found = []
    for module in pkgutil.walk_packages(dash_cockpit.__path__, "dash_cockpit."):
        try:
            loaded = importlib.import_module(module.name)
        except ImportError:
            # a module of an extra that is not installed
            continue
        found.extend(
            value
            for value in vars(loaded).values()
            if isinstance(value, type)
            and dataclasses.is_dataclass(value)
            and value.__module__ == module.name
        )
    return found


def test_no_dataclass_field_has_a_mapping_proxy_as_its_default():
    # Python 3.11 refuses an unhashable default at class creation, and a mappingproxy
    # is hashable only from 3.12: such a default breaks the import on 3.11 alone
    classes = _dataclasses()
    assert len(classes) >= 10
    bad = [
        f"{cls.__module__}.{cls.__name__}.{f.name}"
        for cls in classes
        for f in dataclasses.fields(cls)
        if isinstance(f.default, (MappingProxyType, list, dict, set))
    ]
    assert bad == []
