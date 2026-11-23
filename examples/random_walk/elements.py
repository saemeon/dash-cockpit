"""The example's own element kinds, passed to ``build(elements=ELEMENTS)``.

- ``rows``: a row per item: label, a slider, a lock, cells; the slider emits ``set``
  (on release, or while it moves with ``"updatemode": "drag"``), the lock ``lock`` or
  ``unlock``;
- ``chips``: labelled chips; a removable one emits ``remove``.

Plain Dash components and the kit's parts; no icons. Colours are Mantine's CSS
variables, so the elements follow the light and dark schemes without knowing which.
"""

from dash import html

from dash_cockpit import kit

TONES = {
    "neutral": "var(--mantine-color-text)",
    "up": "var(--mantine-color-red-text)",
    "down": "var(--mantine-color-blue-text)",
    "warn": "var(--mantine-color-orange-text)",
    "muted": "var(--mantine-color-dimmed)",
}
CELL = {"padding": "4px 8px", "textAlign": "right", "whiteSpace": "nowrap"}


def rows(element: dict, id_: dict) -> object:
    """Render a table of rows, each with a slider and a lock that emit events."""
    data = element["data"]
    columns = data.get("columns", [])
    # the first column is the slider's value, the others the cells
    head = html.Tr(
        [
            html.Th(""),
            html.Th(""),
            html.Th(""),
            *(html.Th(c["label"], style=CELL) for c in columns),
        ]
    )
    body = []
    for row in data["rows"]:
        locked = row.get("state") == "locked"
        spec = row["slider"]
        slider = kit.slider(
            id_, row["id"], spec["value"], spec["min"], spec["max"], spec.get("step"),
            updatemode=data.get("updatemode", "mouseup"), disabled=locked, marks=None, allow_direct_input=False,
        )  # fmt: skip
        lock = kit.button(
            id_,
            row["id"],
            "unlock" if locked else "lock",
            "Locked" if locked else "Lock",
            className="ck-lock",
            style=_lock_style(locked),
        )
        label = html.Div(
            [
                html.Div(row["label"], style={"fontWeight": 600}),
                html.Div(
                    row.get("sub", ""),
                    style={"fontSize": "0.8em", "color": TONES["muted"]},
                ),
            ]
        )
        cells = [
            html.Td(row["cells"].get(c["id"], {}).get("display", ""), style=CELL)
            for c in columns[1:]
        ]
        value = html.Td(str(spec["value"]), style={**CELL, "width": "3em"})
        body.append(
            html.Tr(
                [
                    html.Td(label, title=row.get("tip", "")),
                    html.Td(slider, style={"width": "45%", "minWidth": "160px"}),
                    html.Td(lock),
                    value,
                    *cells,
                ]
            )
        )
    return html.Table(
        [html.Thead(head), html.Tbody(body)],
        id=id_,
        style={"width": "100%", "borderCollapse": "collapse"},
    )


def _lock_style(locked: bool) -> dict:
    color = TONES["warn"] if locked else TONES["muted"]
    return {
        "border": f"1px solid {color}",
        "color": color,
        "background": "none",
        "borderRadius": "4px",
        "cursor": "pointer",
        "fontSize": "0.8em",
    }


def chips(element: dict, id_: dict) -> object:
    """Render a row of chips; a removable one has a remove button."""
    found = []
    for item in element["data"]["items"]:
        color = TONES.get(item.get("tone", "neutral"), TONES["neutral"])
        parts = [html.Span(item["label"])]
        if item.get("removable"):
            parts.append(
                kit.button(
                    id_,
                    item["id"],
                    "remove",
                    "x",
                    title="remove",
                    style={
                        "border": "none",
                        "background": "none",
                        "color": color,
                        "cursor": "pointer",
                        "marginLeft": "4px",
                    },
                )
            )
        style = {
            "display": "inline-flex",
            "alignItems": "center",
            "border": f"1px solid {color}",
            "color": color,
            "borderRadius": "12px",
            "padding": "1px 8px",
            "marginRight": "6px",
            "fontSize": "0.85em",
        }
        found.append(html.Span(parts, title=item.get("tip", ""), style=style))
    return html.Div(found, id=id_, style={"margin": "6px 0"})


ELEMENTS = {"rows": rows, "chips": chips}
