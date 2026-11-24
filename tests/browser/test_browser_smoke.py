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

    # the left layout icon folds the sidebar to the rail and opens it again
    left = tab.locator("#ck-ico-left")
    expect(left).to_have_class("ck-ico ck-ico-left ck-on")
    expect(tab.locator("#ck-nav-rail")).to_be_hidden()
    tab.locator("#ck-toggle-left").click()
    expect(left).to_have_class("ck-ico ck-ico-left")
    expect(tab.locator("#ck-nav-rail")).to_be_visible()
    expect(tab.locator("#ck-navbar")).to_be_hidden()
    tab.locator("#ck-toggle-left").click()
    expect(left).to_have_class("ck-ico ck-ico-left ck-on")
    expect(tab.locator("#ck-navbar")).to_be_visible()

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
    tab.goto(regions_url)
    _tiles_drawn(tab, 2)
    sync_api.expect(tab.locator("#ck-top")).to_be_visible()
    assert errors == []
