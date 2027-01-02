"""Legends of a worksheet's color, size and shape encodings, shared by the tools."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

_LEGEND_TYPES = ("color", "size", "shape")


def _legend_type(value: str) -> str:
    """Return a legend type in lower case.

    Returns:
        'color', 'size' or 'shape'.

    Raises:
        ToolFailure: If value is none of these, in any case.
    """
    mark_property = value.lower()
    if mark_property not in _LEGEND_TYPES:
        raise ToolFailure(
            f"Invalid legend type '{value}'. Use: {', '.join(_LEGEND_TYPES)}"
        )
    return mark_property


def _legend_column(ws: etree._Element, mark_property: str) -> str:
    """Return the field the sheet's legend of that type shows.

    The first pane whose ``<encodings>`` has that encoding with a ``column`` counts.

    Returns:
        The encoding's ``column`` reference, e.g. ``[ds].[none:Region:nk]``.

    Raises:
        ToolFailure: If no pane of the sheet has that encoding.
    """
    for enc in ws.findall(f".//pane/encodings/{mark_property}"):
        column = enc.get("column")
        if column:
            return column
    raise ToolFailure(
        f"Worksheet '{ws.get('name', '')}' has no field on {mark_property}. "
        "Add one with add_mark_property."
    )


def _legend_attrs(ws: etree._Element, mark_property: str) -> dict[str, str]:
    """Return the attributes of a dashboard zone showing the sheet's legend.

    A sheet without that encoding fails with the ``ToolFailure`` of
    ``_legend_column``.

    Returns:
        ``name``, ``type-v2``, ``pane-specification-id`` and ``param``, the field the
        legend shows.
    """
    return {
        "name": ws.get("name", ""),
        "type-v2": mark_property,
        "pane-specification-id": "0",
        "param": _legend_column(ws, mark_property),
    }
