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
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    lines = out.stdout.strip().splitlines()  # Dash may print a line of its own first
    return [m for m in lines[-1].split(",") if m] if lines else []


def test_the_core_is_dash_free():
    assert _loaded_after("import dash_cockpit.core, dash_cockpit.core.saved") == []


def test_the_report_is_dash_free():
    pytest.importorskip("dash_reportbuilder")
    assert _loaded_after("import dash_cockpit.report; dash_cockpit.build_report") == []


def test_the_report_imports_the_core_and_reportbuilder_only():
    allowed = set(sys.stdlib_module_names) | {"dash_reportbuilder"}
    outside = {m for m in _imports(SRC / "report.py") if m.split(".")[0] not in allowed and not m.startswith("dash_cockpit.core")}
    assert outside == set()


def test_the_root_is_lazy():
    assert _loaded_after("import dash_cockpit; dash_cockpit.Backend; dash_cockpit.__version__") == []
    assert "dash_mantine_components" in _loaded_after("import dash_cockpit; dash_cockpit.build")


def test_the_kit_imports_no_mantine():
    loaded = _loaded_after("import dash_cockpit.kit, dash_cockpit.kit.components, dash_cockpit.kit.renderers")
    assert "dash" in loaded and "dash_mantine_components" not in loaded


def _imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.add(node.module)
    return found


@pytest.mark.parametrize("path", sorted((SRC / "core").glob("*.py")), ids=lambda p: p.name)
def test_core_modules_import_the_standard_library_only(path):
    outside = {m for m in _imports(path) if m.split(".")[0] not in sys.stdlib_module_names and not m.startswith("dash_cockpit.core")}
    assert outside == set()


@pytest.mark.parametrize("path", sorted((SRC / "kit").glob("*.py")), ids=lambda p: p.name)
def test_kit_modules_import_no_mantine_and_no_shell(path):
    found = _imports(path)
    assert not {m for m in found if m.startswith(("dash_mantine_components", "dash_cockpit.shell", "dash_cockpit._"))}


def test_the_example_depends_on_no_other_project():
    allowed = set(sys.stdlib_module_names) | {"plotly", "backend"}
    # the backends import nothing of dash-cockpit or Dash
    for name in ("backend.py", "mix.py"):
        assert {m.split(".")[0] for m in _imports(EXAMPLE / name)} <= allowed, name
    for path in EXAMPLE.glob("*.py"):
        assert {m.split(".")[0] for m in _imports(path)} <= allowed | {"dash_cockpit", "dash", "elements", "mix"}, path.name
