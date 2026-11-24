"""The story script in a real browser (headless Chrome, file://): skipped without Chrome."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from dash_cockpit.story.core import Step
from dash_cockpit.story.html import to_html

CHROME = next(
    (
        p
        for p in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            shutil.which("google-chrome") or "",
            shutil.which("chromium") or "",
        )
        if p and Path(p).exists()
    ),
    None,
)
pytestmark = pytest.mark.skipif(CHROME is None, reason="Chrome not installed")


def _figure(title: str) -> dict:
    return {
        "data": [{"type": "bar", "x": [1, 2, 3], "y": [3, 1, 2]}],
        "layout": {"title": {"text": title}},
    }


def _dom(path: Path, budget_ms: int = 4000) -> str:
    out = subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            f"--virtual-time-budget={budget_ms}",
            "--window-size=1280,800",
            "--dump-dom",
            path.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return out.stdout


def _drawn(dom: str) -> list[str]:
    """Return the steps (data-step) whose panel holds a drawn chart."""
    found = []
    for step, body in re.findall(
        r'<div class="ck-story-panel[^"]*" data-step="(\d+)">(.*?)</div></div>', dom
    ):
        if "main-svg" in body:
            found.append(step)
    return found


def test_a_broken_figure_shows_a_note_and_the_others_still_draw(tmp_path):
    steps = [Step(f"s{i}", figure=_figure(f"t{i}")) for i in range(2)]
    page = to_html(steps, plotly="inline")
    broken = re.sub(
        r'(<script type="application/json" class="ck-story-figure-data"[^>]*>).*?(</script>)',
        r"\1{broken\2",
        page,
        count=1,
    )
    assert broken != page
    path = tmp_path / "story.html"
    path.write_text(broken, encoding="utf-8")
    dom = _dom(path)
    assert "could not be drawn" in dom
    assert dom.count("main-svg") > 0


def test_without_plotly_the_page_says_so_after_a_while(tmp_path):
    page = to_html([Step("a", figure=_figure("t"))], plotly="cdn")
    page = re.sub(r'<script src="https://cdn\.plot\.ly[^"]*"></script>', "", page)
    path = tmp_path / "story.html"
    path.write_text(page, encoding="utf-8")
    dom = _dom(path, budget_ms=30000)
    assert "plotly.js did not load" in dom


def test_panels_are_drawn_near_the_active_step_only(tmp_path):
    steps = [Step(f"s{i}", figure=_figure(f"t{i}")) for i in range(6)]
    path = tmp_path / "story.html"
    to_html(steps, path, plotly="inline")
    dom = _dom(path)
    drawn = dom.count('data-drawn="1"')
    assert 1 <= drawn <= 2
