"""The report dialog over app pages (D10): every tile listed page by page in the order of the page's areas; a project's report kinds reach ``build_report``."""

import pytest
from shell_helpers import dispatch, item, key_of, load_example

import dash_cockpit

report = pytest.importorskip(
    "dash_cockpit.report", reason="dash-reportbuilder not installed (extra report)"
)
from dash_cockpit.report import ui  # noqa: E402


@pytest.fixture(scope="module")
def pages():
    module = load_example("pages")
    app = dash_cockpit.build(
        module.SCENARIO,
        title="T",
        start=module.START,
        pages=module.PAGES,
        report=report.plugin(),
    )
    return app, module.START


def _open(app, state, pathname):
    key = key_of(app, "..ck-report-modal.opened...ck-report-tiles.children")
    outputs = [
        item(i, p, out=True)
        for i, p in (
            ("ck-report-modal", "opened"),
            ("ck-report-tiles", "children"),
            ("ck-report-tiles", "value"),
            ("ck-report-title", "value"),
        )
    ]
    return dispatch(
        app,
        key,
        [item("ck-report", "n_clicks", 1)],
        [item("ck-state", "data", state), item("ck-url", "pathname", pathname)],
        outputs,
        ["ck-report.n_clicks"],
    )


def _labels(response) -> list[tuple[str, str]]:
    return [
        (c["props"]["value"], c["props"]["label"])
        for c in response["ck-report-tiles"]["children"]["props"]["children"]
    ]


def test_the_dialog_lists_the_app_pages_in_the_order_of_their_areas(pages):
    app, start = pages
    response = _open(app, start, "/detail")
    # the page's tiles checked, in its areas' order: level, growth, summary
    assert response["ck-report-tiles"]["value"] == ["walk-2", "walk-3", "walk-4"]
    assert response["ck-report-title"]["value"] == "Detail"
    # every tile once, under the first app page that places it
    assert _labels(response) == [
        ("walk-7", "Overview › Context"),  # noqa: RUF001
        ("walk-2", "Overview › Level"),  # noqa: RUF001 - the separator users see
        ("walk-4", "Overview › Summary"),  # noqa: RUF001
        ("walk-3", "Detail › Growth"),  # noqa: RUF001
        ("walk-6", "Baseline › Level"),  # noqa: RUF001
    ]


def test_a_report_keeps_the_dialogs_order_and_gets_the_kinds(pages, monkeypatch):
    app, start = pages
    seen = {}

    def build_report(recipe, backends, **kwargs):
        seen.update(order=recipe["order"], **kwargs)
        return b"x"

    monkeypatch.setattr(report, "build_report", build_report)
    kinds = {"chips": lambda element: []}
    found, note = ui.download(
        start,
        ["walk-6", "walk-3", "walk-2"],
        "html",
        "R",
        _cockpit(app, start),
        kinds=kinds,
    )
    assert note == "" and found is not None
    assert seen["order"] == ["walk-2", "walk-3", "walk-6"]
    assert seen["kinds"] is kinds


def _cockpit(app, start):
    """Return the context of an app over the pages example."""
    from dash_cockpit.shell import app as shell_app
    from dash_cockpit.shell.context import Cockpit
    from dash_cockpit.shell.options import options

    module = load_example("pages")
    found, _ = shell_app.load(module.SCENARIO)
    return Cockpit(found, start, options(start, title="T", pages=module.PAGES))


def test_the_plugin_takes_the_kinds():
    kinds = {"chips": lambda element: []}
    assert report.plugin(kinds=kinds).kinds == kinds
    assert report.plugin().kinds == {}
