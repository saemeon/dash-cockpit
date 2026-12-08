"""The pages example in a real browser (Playwright, headless Chromium): the shell's clientside callbacks work and log no error.

Skipped without Playwright (group ``browser``) or without its Chromium
(``uv run playwright install chromium``). Run only these: ``uv run pytest -m browser``.
"""

import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))

from shell_helpers import load_example

from dash_cockpit.shell.nav import NAVBAR_RAIL

sync_api = pytest.importorskip(
    "playwright.sync_api", reason="playwright not installed (group browser)"
)

pytestmark = pytest.mark.browser

#: A large window: the sidebar's layout icon shows, the burger does not.
VIEWPORT = {"width": 1400, "height": 900}
TIMEOUT_MS = 15_000
#: The settings button of the level tile (walk-2); Dash writes a dict id as JSON.
LEVEL_SETTINGS = '[aria-label="Settings"][id*=\'"node":"walk-2"\']'


@pytest.fixture(scope="module")
def browser() -> Iterator[object]:
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except sync_api.Error as e:
            if "Executable doesn't exist" not in str(e):
                raise
            pytest.skip(
                "Chromium for Playwright not installed: uv run playwright install chromium"
            )
        yield chromium
        chromium.close()


def _serve(app) -> Iterator[str]:
    """Serve a Dash app on a free local port in a thread; yield its address."""
    from werkzeug.serving import WSGIRequestHandler, make_server

    class Quiet(WSGIRequestHandler):
        def log_request(self, *args, **kwargs) -> None:
            pass

    server = make_server(
        "127.0.0.1", 0, app.server, threaded=True, request_handler=Quiet
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        thread.join()


@pytest.fixture(scope="module")
def pages_url() -> Iterator[str]:
    yield from _serve(load_example("pages").app)


@pytest.fixture(scope="module")
def regions_url() -> Iterator[str]:
    yield from _serve(load_example("regions").app)


@pytest.fixture
def page(browser) -> Iterator[tuple[object, list[str]]]:
    """Yield a fresh page (no stored choices) and the list its console errors go to."""
    context = browser.new_context(viewport=VIEWPORT)
    context.set_default_timeout(TIMEOUT_MS)
    tab = context.new_page()
    errors: list[str] = []
    tab.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    tab.on("pageerror", lambda e: errors.append(f"page error: {e}"))
    yield tab, errors
    context.close()


def _tiles_drawn(tab, at_least: int) -> None:
    """Wait until at least ``at_least`` tiles hold a drawn chart."""
    tab.wait_for_function(
        "n => document.querySelectorAll('.ck-tile .main-svg').length >= n", arg=at_least
    )


def _choose(tab, control: str, value: str) -> None:
    """Click the segment ``value`` of the header's segmented control ``control``."""
    tab.locator(f'#{control} input[value="{value}"] + label').click()


def test_the_pages_example_works_in_a_browser(page, pages_url):
    tab, errors = page
    expect = sync_api.expect
    expect.set_options(timeout=TIMEOUT_MS)
    tab.goto(pages_url)

    # the page loads with its tiles drawn
    _tiles_drawn(tab, 2)
    assert tab.locator(".ck-tile").count() >= 2

    # the rail of page icons always shows; the left layout icon folds the panel
    # beside it and opens it again
    left = tab.locator("#ck-ico-left")
    rail, panel = tab.locator("#ck-nav-rail"), tab.locator("#ck-navbar")
    expect(left).to_have_class("ck-ico ck-ico-left ck-on")
    expect(rail).to_be_visible()
    expect(panel).to_be_visible()
    assert rail.bounding_box()["x"] < panel.bounding_box()["x"]
    # the rail is the navigation: the named links show only on a small window
    expect(tab.locator("#ck-nav")).to_be_hidden()
    tab.locator("#ck-toggle-left").click()
    expect(left).to_have_class("ck-ico ck-ico-left")
    expect(rail).to_be_visible()
    expect(panel).to_be_hidden()
    tab.locator("#ck-toggle-left").click()
    expect(left).to_have_class("ck-ico ck-ico-left ck-on")
    expect(panel).to_be_visible()
    # the current page's icon folds and unfolds the panel too
    current = rail.locator("button[id*='ck-rail']")
    expect(current).to_have_count(1)
    current.click()
    expect(panel).to_be_hidden()
    expect(left).to_have_class("ck-ico ck-ico-left")
    # another page's icon goes to its page and leaves the panel folded
    rail.locator('a[href="/detail"]').click()
    expect(tab).to_have_url(pages_url + "detail")
    expect(rail.locator("button[id*='detail']")).to_have_count(1)
    expect(panel).to_be_hidden()
    rail.locator("button[id*='ck-rail']").click()
    expect(panel).to_be_visible()
    # and open: the panel stays open on the next page
    rail.locator('a[href="/overview"]').click()
    expect(tab).to_have_url(pages_url + "overview")
    expect(panel).to_be_visible()
    expect(left).to_have_class("ck-ico ck-ico-left ck-on")
    _tiles_drawn(tab, 2)

    # a tile's settings icon opens its settings in the drawer (the level tile: the
    # context line above it has no controls)
    tab.locator(LEVEL_SETTINGS).click()
    # Mantine names the drawer's own body after the drawer's id: "ck-drawer-body" too
    drawer = tab.locator("#ck-drawer-body:not(.mantine-Drawer-body)")
    expect(drawer).to_be_visible()
    expect(drawer.locator("input").first).to_be_visible()
    # the drawer's overlay covers the header: Escape closes it first
    tab.keyboard.press("Escape")
    expect(drawer).to_be_hidden()
    # "Docked": the settings icon opens them in the docked panel on the right
    _choose(tab, "ck-place-choice", "docked")
    tab.locator(LEVEL_SETTINGS).click()
    expect(tab.locator("#ck-aside-panel")).to_be_visible()
    expect(tab.locator("#ck-aside-body input").first).to_be_visible()
    expect(drawer).to_be_hidden()
    # back to "Drawer": the open settings move to the drawer
    _choose(tab, "ck-place-choice", "drawer")
    expect(drawer.locator("input").first).to_be_visible()
    tab.keyboard.press("Escape")
    expect(drawer).to_be_hidden()

    # the colour scheme switch changes the scheme in force
    root = tab.locator("html")
    _choose(tab, "ck-scheme-choice", "dark")
    expect(root).to_have_attribute("data-mantine-color-scheme", "dark")
    _choose(tab, "ck-scheme-choice", "light")
    expect(root).to_have_attribute("data-mantine-color-scheme", "light")

    # the presets dialog opens and closes
    tab.locator("#ck-presets").click()
    expect(tab.locator("#ck-presets-name")).to_be_visible()
    tab.keyboard.press("Escape")
    expect(tab.locator("#ck-presets-name")).to_be_hidden()

    # Ctrl+K opens the command palette
    tab.locator("#ck-main").click(position={"x": 5, "y": 5})
    tab.keyboard.press("Control+k")
    expect(tab.locator("#ck-palette-select")).to_be_visible()
    tab.keyboard.press("Escape")
    expect(tab.locator("#ck-palette-select")).to_be_hidden()

    # an (i) opens its popover
    popover = tab.locator(".mantine-Popover-dropdown")
    expect(popover).to_have_count(0)
    tab.locator(".ck-tile .ck-info-button").first.click()
    expect(popover).to_be_visible()
    expect(popover).not_to_have_text("")
    tab.locator("#ck-main").click(position={"x": 5, "y": 5})
    expect(popover).to_be_hidden()
    # Escape closes it too (the focus moves into the popover's text when it opens)
    tab.locator(".ck-tile .ck-info-button").first.click()
    expect(popover).to_be_visible()
    tab.keyboard.press("Escape")
    expect(popover).to_be_hidden()

    assert errors == []


def test_the_regions_example_loads_in_a_browser(page, regions_url):
    tab, errors = page
    expect = sync_api.expect
    tab.goto(regions_url)
    _tiles_drawn(tab, 2)
    expect(tab.locator("#ck-top")).to_be_visible()
    # no group is left for the sidebar's panel: the rail alone, no left layout icon
    rail = tab.locator("#ck-nav-rail")
    expect(rail).to_be_visible()
    expect(tab.locator("#ck-navbar")).to_be_hidden()
    expect(tab.locator("#ck-toggle-left")).to_be_hidden()
    navbar = tab.locator(".ck-navbar-shell")
    assert navbar.bounding_box()["width"] == NAVBAR_RAIL
    # the current page's icon has nothing to fold; another icon goes to its page
    rail.locator("button[id*='ck-rail']").click()
    rail.locator('a[href="/compare"]').click()
    expect(tab).to_have_url(regions_url + "compare")
    assert navbar.bounding_box()["width"] == NAVBAR_RAIL
    assert errors == []


def test_a_small_window_keeps_the_burger_and_the_hidden_sidebar(browser, pages_url):
    expect = sync_api.expect
    context = browser.new_context(viewport={"width": 600, "height": 800})
    context.set_default_timeout(TIMEOUT_MS)
    tab = context.new_page()
    errors: list[str] = []
    tab.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    tab.on("pageerror", lambda e: errors.append(f"page error: {e}"))
    try:
        tab.goto(pages_url)
        tab.wait_for_selector(".ck-tile")
        # no rail, no left layout icon; the sidebar is off the window
        expect(tab.locator("#ck-nav-rail")).to_be_hidden()
        expect(tab.locator("#ck-toggle-left")).to_be_hidden()
        expect(tab.locator("#ck-navbar")).not_to_be_in_viewport()
        # the burger opens it: the named page links above the group controls
        tab.locator("#ck-burger-mobile").click()
        expect(tab.locator("#ck-nav")).to_be_in_viewport()
        expect(tab.locator("#ck-nav a").first).to_be_visible()
        expect(tab.locator("#ck-navbar")).to_be_in_viewport()
        expect(tab.locator("#ck-nav-rail")).to_be_hidden()
        assert errors == []
    finally:
        context.close()
