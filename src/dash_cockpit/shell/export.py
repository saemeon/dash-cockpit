"""Server-side download of one tile: its export elements as CSV files and house-style files, one file or a zip."""

import base64
import csv
import io
import logging
import re
import zipfile
from collections.abc import Callable, Mapping

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.elements import Table, flatten
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import State, index, run_node

logger = logging.getLogger("dash_cockpit")

#: A project's exporters: ``export_kind -> (file extension, function(table, title) -> bytes)``.
Exporters = Mapping[str, tuple[str, Callable[[Table, str], bytes]]]


def slug(text: str) -> str:
    """Return a file-name-safe stem of a title (letters, digits, ``-``), at most 40 characters."""
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()[:40] or "tile"


def _csv(found: Table) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(found["columns"])
    writer.writerows(found["rows"])
    return out.getvalue().encode()


def _stem(state: State, node_id: str) -> str:
    node = index(state).get(node_id, {})
    return f"{slug(node.get('title') or node.get('view') or 'tile')}-{node_id}"


def files(
    state: State,
    node_id: str,
    backends: Mapping[str, Backend],
    exporters: Exporters,
    *,
    memo: Memo | None = None,
    deployment: Mapping[str, object] | None = None,
) -> dict[str, bytes]:
    """Return the files of a tile's download by name: each element's table as CSV, and its house-style file where an exporter of its ``export_kind`` is given (``deployment``: as ``run_node``'s)."""
    # a container's elements, each a file of its own
    elements = flatten(
        run_node(
            state, node_id, backends, export=True, memo=memo, deployment=deployment
        )
    )
    stem = _stem(state, node_id)
    found: dict[str, bytes] = {}
    for i, element in enumerate(elements):
        if not isinstance(element, dict):
            continue
        name = f"{stem}-{slug(str(element.get('id', i)))}"
        data = (
            element.get("data")
            if element.get("kind") == "table"
            else element.get("table")
        )
        if isinstance(data, dict) and "columns" in data and "rows" in data:
            try:
                found[name + ".csv"] = _csv(data)
            except Exception:
                logger.exception(
                    "table not written as CSV: node=%s element=%s", node_id, name
                )
                continue
            exporter = exporters.get(element.get("export_kind", ""))
            if exporter is not None:
                extension, draw = exporter
                try:
                    found[f"{name}.{extension}"] = draw(
                        data, str(element.get("title", ""))
                    )
                except Exception:
                    logger.exception(
                        "exporter %s failed: node=%s",
                        element.get("export_kind"),
                        node_id,
                    )
    return found


def download(
    state: State,
    node_id: str,
    backends: Mapping[str, Backend],
    exporters: Exporters,
    *,
    memo: Memo | None = None,
    deployment: Mapping[str, object] | None = None,
) -> dict | None:
    """Return the ``dcc.Download`` data of a tile: one file, or a zip of several; None when there is nothing to download."""
    found = files(state, node_id, backends, exporters, memo=memo, deployment=deployment)
    if not found:
        return None
    if len(found) == 1:
        name, content = next(iter(found.items()))
    else:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for file_name, file_content in found.items():
                archive.writestr(file_name, file_content)
        name, content = f"{_stem(state, node_id)}.zip", buffer.getvalue()
    return {
        "content": base64.b64encode(content).decode(),
        "filename": name,
        "base64": True,
    }
