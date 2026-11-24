"""The colour scheme in every view's context: ``context["theme"]``, the scheme and a few palette tokens of the shell's (Mantine's default) theme.

Part of the run contract: views get it on screen, in reports, in stories and in
``check_backend``. Plain data only; the shell derives any Mantine-specific theme part
from it, never copies the values.
"""

#: The colour schemes.
SCHEMES = ("light", "dark")
#: The palette tokens of each scheme: the page's ``background``, a ``surface`` a shade
#: off it, ``text``, ``dimmed`` text, ``border``, ``grid`` lines and the ``primary``
#: colour (Mantine's default theme: white and gray, its dark scale, blue).
PALETTES = {
    "light": {
        "background": "#ffffff",
        "surface": "#f8f9fa",
        "text": "#000000",
        "dimmed": "#868e96",
        "border": "#dee2e6",
        "grid": "#e9ecef",
        "primary": "#228be6",
    },
    "dark": {
        "background": "#242424",
        "surface": "#2e2e2e",
        "text": "#c9c9c9",
        "dimmed": "#828282",
        "border": "#424242",
        "grid": "#3b3b3b",
        "primary": "#1971c2",
    },
}


def theme(scheme: object = None) -> dict:
    """Return what ``context["theme"]`` holds: ``{"scheme": "light" | "dark", "palette": {token: colour}}``; anything but ``"dark"`` is light."""
    name = "dark" if scheme == "dark" else "light"
    return {"scheme": name, "palette": dict(PALETTES[name])}
