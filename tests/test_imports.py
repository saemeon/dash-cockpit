"""Import rules: the core imports the standard library only; the kit no Mantine; the root is lazy."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "dash_cockpit"
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "random_walk"
DASH = ("dash", "dash_mantine_components", "dash_snap_grid", "plotly")


def _loaded_after(statement: str) -> list[str]:
    code = f"import sys; {statement}; print(','.join(m for m in {DASH!r} if m in sys.modules))"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    lines = out.stdout.strip().splitlines()  # Dash may print a line of its own first
    return [m for m in lines[-1].split(",") if m] if lines else []


def test_the_core_is_dash_free():
    assert _loaded_after("import dash_cockpit.core, dash_cockpit.core.saved") == []


def test_the_report_is_dash_free():
    pytest.importorskip(
        "dash_reportbuilder", reason="dash-reportbuilder not installed (extra report)"
    )
    assert _loaded_after("import dash_cockpit.report; dash_cockpit.build_report") == []


def test_the_report_imports_the_core_and_reportbuilder_only():
    allowed = set(sys.stdlib_module_names) | {"dash_reportbuilder"}
    outside = {
        m
        for m in _imports(SRC / "report" / "__init__.py")
        if m.split(".")[0] not in allowed
        and not m.startswith(("dash_cockpit.core", "dash_cockpit.report"))
    }
    assert outside == set()


def test_the_root_is_lazy():
    assert (
        _loaded_after(
            "import dash_cockpit; dash_cockpit.Backend; dash_cockpit.__version__"
        )
        == []
    )
    assert "dash_mantine_components" in _loaded_after(
        "import dash_cockpit; dash_cockpit.build"
    )


def test_the_story_core_and_html_file_are_dash_free():
    assert (
        _loaded_after("import dash_cockpit.story.core, dash_cockpit.story.html") == []
    )


def test_the_kit_imports_no_mantine():
    loaded = _loaded_after(
        "import dash_cockpit.kit, dash_cockpit.kit.components, dash_cockpit.kit.renderers"
    )
    assert "dash" in loaded and "dash_mantine_components" not in loaded


def _imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.add(node.module)
    return found


@pytest.mark.parametrize(
    "path", sorted((SRC / "core").glob("*.py")), ids=lambda p: p.name
)
def test_core_modules_import_the_standard_library_only(path):
    outside = {
        m
        for m in _imports(path)
        if m.split(".")[0] not in sys.stdlib_module_names
        and not m.startswith("dash_cockpit.core")
    }
    assert outside == set()


@pytest.mark.parametrize(
    "path", sorted((SRC / "kit").glob("*.py")), ids=lambda p: p.name
)
def test_kit_modules_import_no_mantine_and_no_shell(path):
    found = _imports(path)
    assert not {
        m
        for m in found
        if m.startswith(
            ("dash_mantine_components", "dash_cockpit.shell", "dash_cockpit._")
        )
    }


def test_the_example_depends_on_no_other_project():
    allowed = set(sys.stdlib_module_names) | {"plotly", "backend"}
    # the backends import nothing of dash-cockpit or Dash
    for name in ("backend.py", "mix.py"):
        assert {m.split(".")[0] for m in _imports(EXAMPLE / name)} <= allowed, name
    for path in EXAMPLE.glob("*.py"):
        assert {m.split(".")[0] for m in _imports(path)} <= allowed | {
            "dash_cockpit",
            "dash",
            "elements",
            "mix",
        }, path.name


_BACKEND = "{'id': 'b', 'title': 'B', 'groups': {'g': {'label': 'G'}}, 'views': {'v': {'label': 'V', 'run': lambda v, c: []}}}"


def test_the_shell_loads_no_grid_without_grid_pages():
    assert "dash_snap_grid" not in _loaded_after(
        f"import dash_cockpit; dash_cockpit.build({_BACKEND}, title='T')"
    )


def test_the_shell_and_core_run_without_the_grid_package():
    code = (
        "import sys; sys.modules['dash_snap_grid'] = None\n"  # as if not installed: its import fails
        "import json, dash_cockpit\n"
        "from dash_cockpit.core.saved import decode_link, encode_link\n"
        "from dash_cockpit import grid\n"
        "from dash_cockpit.shell import page\n"
        f"app = dash_cockpit.build({_BACKEND}, title='T', grid=grid.plugin(['b-1']))\n"
        "state = {'v': 1, 'nodes': [{'id': 'b-1', 'backend': 'b', 'group': 'g', 'values': {}}, {'id': 'b-2', 'backend': 'b', 'view': 'v', 'parent': 'b-1', 'values': {}, 'pos': [0, 0, 6, 4]}]}\n"
        "backends = {'b': dash_cockpit.as_backend(" + _BACKEND + ")}\n"
        "found, _, notes = decode_link(encode_link(state, backends))\n"
        "assert found['nodes'][1]['pos'] == [0, 0, 6, 4] and notes == []\n"
        "main = json.dumps(page.main(state, 'b-1', backends, grid=grid.plugin(['b-1'])), default=lambda o: o.to_plotly_json())\n"
        "assert grid.MISSING in main and 'ck-tile' in main and not grid.available()\n"
        "print('ok')\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stderr[-2000:]


def test_only_the_grid_imports_the_grid():
    for path in SRC.rglob("*.py"):
        if "grid" in path.relative_to(SRC).parts[:1]:
            continue
        found = {
            m
            for m in _imports(path)
            if m.startswith(("dash_cockpit.grid", "dash_snap_grid"))
        }
        assert found == set(), path


#: The modules loaded on demand: they register through ``build`` arguments (BP §4.3).
ON_DEMAND = ("grid", "palette", "presets", "report", "story")


@pytest.mark.parametrize(
    "path", sorted((SRC / "shell").glob("*.py")), ids=lambda p: p.name
)
def test_the_shell_imports_no_on_demand_module(path):
    # every import, also inside a function, under TYPE_CHECKING, of a name from the
    # root (``from dash_cockpit import grid``) or by a string (``import_module``)
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)
    found = {
        m
        for m in names
        if m.split(".")[:2] in (["dash_cockpit", name] for name in ON_DEMAND)
    }
    assert found == set()


def test_the_preset_store_and_actions_are_dash_free():
    assert (
        _loaded_after(
            "import dash_cockpit.presets, dash_cockpit.presets.store, dash_cockpit.presets.actions"
        )
        == []
    )
    assert "dash_mantine_components" in _loaded_after(
        "import dash_cockpit.presets; dash_cockpit.presets.plugin"
    )


@pytest.mark.parametrize("name", ["store.py", "actions.py"])
def test_the_preset_store_and_actions_import_the_core_only(name):
    outside = {
        m
        for m in _imports(SRC / "presets" / name)
        if m.split(".")[0] not in sys.stdlib_module_names
        and not m.startswith(("dash_cockpit.core", "dash_cockpit.presets"))
    }
    assert outside == set()


def test_nothing_outside_the_presets_imports_them():
    for path in SRC.rglob("*.py"):
        if "presets" in path.relative_to(SRC).parts[:1]:
            continue
        assert not {
            m for m in _imports(path) if m.startswith("dash_cockpit.presets")
        }, path


BLOCKED = ("dash", "dash_mantine_components", "plotly", "flask")


def test_the_core_works_with_dash_blocked():
    # H6: the core stays installable without Dash; as if not installed, its import fails
    code = (
        f"import sys\nfor m in {BLOCKED!r}: sys.modules[m] = None\n"
        "import pkgutil, importlib, dash_cockpit.core as core\n"
        "for m in pkgutil.iter_modules(core.__path__): importlib.import_module('dash_cockpit.core.' + m.name)\n"
        "from dash_cockpit.core import saved, state\n"
        "backend = {'id': 'b', 'title': 'B', 'groups': {'g': {'label': 'G', 'controls': [{'key': 'n', 'label': 'N', 'kind': 'number', 'default': 3}]}},"
        " 'views': {'v': {'label': 'V', 'run': lambda v, c: [{'kind': 'text', 'data': str(v['n'])}]}}}\n"
        "backends = {'b': core.as_backend(backend)}\n"
        "start = state.start_state(backends)\n"
        "assert state.run_node(start, 'b-2', backends) == [{'kind': 'text', 'data': '3'}]\n"
        "found, _, notes = saved.decode_link(saved.encode_link(start, backends))\n"
        "assert notes == [] and found['nodes'][0]['values'] == {'n': 3}\n"
        "print('ok')\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stderr[-2000:]


#: The core's names that dash-cockpit's own packages use beyond ``core.__all__`` (the
#: names backends and consumers use), by module, each with its reason.
LIBRARY = {
    # the shell, the grid, the report and the stories walk, draw and edit the state
    "dash_cockpit.core.state": {
        "area",  # a tile's area in a layout template
        "chain",  # a tile's groups, for a report's headings
        "children",  # a group's tiles and bands
        "hook",  # whether a control's change reaches on_event
        "is_group",  # a tile or a group node
        "is_pos",  # the grid's positions
        "loose",  # the tiles of no group, on the first page
        "on_page",  # the nodes a group page draws
        "own_controls",  # a node's own controls, drawn in the settings
        "folded_sections",  # the sections that start folded in the settings
        "page_of",  # the group page of a path (reports without app pages)
        "pages",  # the top-level groups: the pages without app pages
        "ref_choices",  # the group nodes a ref control may name
        "reference",  # the group a tile compares with
        "reference_key",  # a compared group's values in a tile's hash
        "set_layout",  # a group's choice of layout template
        "shared_key",  # a group's shared values in a tile's hash
        "span",  # a tile's width
        "template",  # a group's layout template
    },
    # the kit draws controls; the shell reads their changes and visibility
    "dash_cockpit.core.controls": {"coerce_one", "default", "options", "visible"},
    # the kit draws containers; downloads and reports write nested elements
    # the kit draws a note's error only on request (without_detail)
    "dash_cockpit.core.elements": {
        "CONTAINERS",
        "MAX_NESTING",
        "flatten",
        "without_detail",
    },
    # the tiles' memo is keyed by a digest of the request
    "dash_cockpit.core.shared": {"digest"},
    # the preset store and the report reader keep the limits of the saved formats
    "dash_cockpit.core.saved": {"MAX_JSON", "MAX_TITLE", "decode_token"},
    # build and reports read lazy backends
    "dash_cockpit.core.backend": {"as_lazy"},
    # an app page's groups, drawn in its navbar
    "dash_cockpit.core.pages": {"page_groups"},
}


def _core_names(path: Path) -> set[tuple[str, str]]:
    """Return ``(module, name)`` of each core name a file imports or reads from ``core``."""
    tree = ast.parse(path.read_text())
    aliases = {
        a.asname or a.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "dash_cockpit"
        for a in node.names
        if a.name == "core"
    }
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "dash_cockpit.core"
        ):
            found |= {(node.module, a.name) for a in node.names}
        elif (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in aliases
        ):
            found.add(("dash_cockpit.core", node.attr))
    return found


@pytest.mark.parametrize(
    "path",
    sorted(
        p
        for p in [*SRC.rglob("*.py"), *EXAMPLE.glob("*.py")]
        if p.parent != SRC / "core"
    ),
    ids=lambda p: f"{p.parent.name}/{p.name}",
)
def test_code_outside_the_core_uses_its_public_names(path):
    import dash_cockpit.core

    public = set(dash_cockpit.core.__all__)
    # the examples are consumers: the public names only
    library = SRC in path.parents
    outside = {
        (module, name)
        for module, name in _core_names(path)
        if name not in public and not (library and name in LIBRARY.get(module, set()))
    }
    assert outside == set()
