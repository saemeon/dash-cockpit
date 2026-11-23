"""An isolated story core: steps of text and Plotly figures, written to one HTML file.

No Dash import. The scroll script and the CSS in `static/` are the same files a Dash page
serves as assets, so a story looks and behaves the same in both.
"""

import html
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

STATIC = Path(__file__).parent / "static"


@dataclass(frozen=True)
class Step:
    """One step: a heading, a text and the figure shown while it is active.

    Parameters
    ----------
    heading
        The step's heading.
    text
        The step's text; a blank line starts a new paragraph.
    figure
        A Plotly figure, as a dict or a `plotly.graph_objects.Figure`.
    """

    heading: str
    text: str
    figure: Any


def figure_dict(figure: object) -> dict:
    """Return a figure as a JSON-safe dict (numpy arrays and dates encoded)."""
    to_json = getattr(figure, "to_json", None)
    if callable(to_json):
        return json.loads(to_json())
    try:
        from plotly.utils import PlotlyJSONEncoder
    except ImportError:
        return json.loads(json.dumps(figure))
    return json.loads(json.dumps(figure, cls=PlotlyJSONEncoder))


def step_html(index: int, step: Step) -> str:
    """Return the HTML of one text step."""
    paragraphs = [p.strip() for p in step.text.split("\n\n") if p.strip()]
    body = "".join(f"<p>{html.escape(p)}</p>" for p in paragraphs)
    return (
        f'<section class="story-step" data-step="{index}">'
        f"<h2>{html.escape(step.heading)}</h2>{body}</section>"
    )


def plotly_tag(plotly: Literal["cdn", "inline"]) -> str:
    """Return the script tag that loads plotly.js, from the CDN or inline."""
    from plotly import offline

    if plotly == "inline":
        return f"<script>{offline.get_plotlyjs()}</script>"
    if plotly == "cdn":
        version = offline.get_plotlyjs_version()
        return f'<script src="https://cdn.plot.ly/plotly-{version}.min.js"></script>'
    raise ValueError(f"plotly must be 'cdn' or 'inline', not {plotly!r}")


def to_html(
    steps: list[Step],
    path: str | Path,
    *,
    title: str = "",
    plotly: Literal["cdn", "inline"] = "cdn",
) -> Path:
    """Write the story as one self-contained HTML file and return its path.

    Parameters
    ----------
    steps
        The steps, in reading order.
    path
        The file to write.
    title
        The page title, also shown above the story.
    plotly
        Where plotly.js comes from: "cdn" (small file, needs internet) or "inline"
        (about 5 MB, works offline).
    """
    figures = json.dumps([figure_dict(s.figure) for s in steps]).replace("</", "<\\/")
    text = "".join(step_html(i, s) for i, s in enumerate(steps))
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{(STATIC / "story.css").read_text()}</style>
{plotly_tag(plotly)}
</head>
<body>
<header class="story-header"><h1>{html.escape(title)}</h1></header>
<div class="story" data-mode="static">
  <script type="application/json" class="story-figures">{figures}</script>
  <div class="story-text">{text}</div>
  <div class="story-sticky"><div class="story-chart"></div></div>
</div>
<script>{(STATIC / "story.js").read_text()}</script>
</body>
</html>
"""
    out = Path(path)
    out.write_text(page, encoding="utf-8")
    return out
