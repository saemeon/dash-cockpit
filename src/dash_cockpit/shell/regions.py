"""Regions of the app's layout where the controls of a group node show on every page (``build(regions=...)``); app data like the pages, which the state and the saved formats do not know."""

from collections.abc import Collection, Mapping

from dash_cockpit.core.state import State, index, is_group

#: The regions a group's controls may be placed in, on every page: ``"left"``, the
#: sidebar above the page's own groups; ``"top"``, a band above the page's tiles;
#: ``"bottom"``, the bottom panel (the AppShell's footer); ``"right"``, the aside, above
#: the docked settings.
REGIONS = ("left", "top", "bottom", "right")

#: The regions that collapse (``build(collapsed=...)``): the top band does not.
COLLAPSIBLE = ("left", "bottom", "right")


def as_regions(raw: object, state: State) -> dict[str, str]:
    """Return the app's placed groups, group node id -> region, in the order given: the groups whose controls show in that region on every page.

    The node ids are those of the app's start state, as in ``Page.place``. Raises
    ``ValueError`` on a value that is not a mapping, a node the state lacks, a tile, or
    a region not in ``REGIONS``.
    """
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError(
            f"regions is a mapping of group node id -> region, not {raw!r}"
        )
    nodes = index(state)
    problems = []
    for node_id, region in raw.items():
        if node_id not in nodes:
            problems.append(f"no node {node_id!r}")
        elif not is_group(nodes[node_id]):
            problems.append(f"{node_id!r} is a tile, not a group")
        if region not in REGIONS:
            problems.append(f"{node_id!r}: region {region!r} is not one of {REGIONS}")
    if problems:
        raise ValueError(f"regions: {problems}")
    return dict(raw)


def in_region(regions: Mapping[str, str], region: str) -> list[str]:
    """Return the group node ids placed in a region, in the order given."""
    return [n for n, r in regions.items() if r == region]


def as_collapsed(raw: object) -> frozenset[str]:
    """Return the regions the app starts collapsed; the viewer's choice in the browser wins later.

    Raises ``ValueError`` on a value that is not a list of regions in ``COLLAPSIBLE``.
    """
    if raw is None:
        return frozenset()
    if isinstance(raw, str | Mapping) or not isinstance(raw, Collection):
        raise ValueError(f"collapsed is a list of regions, not {raw!r}")
    if unknown := [r for r in raw if r not in COLLAPSIBLE]:
        raise ValueError(f"collapsed: {unknown!r} not in {COLLAPSIBLE}")
    return frozenset(raw)
