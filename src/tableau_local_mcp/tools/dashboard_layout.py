"""MCP tool that sets the dashboard size."""

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_sizing import _resize_note
from tableau_local_mcp.dashboard_xml import (
    _check_dashboard_size,
    _dashboard_size,
    _find_dashboard,
    _set_fixed_size,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook


class SetDashboardDeviceInput(BaseModel):
    """Input for setting a dashboard's size mode."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    size_type: str = Field(default="fixed", description="'fixed', 'automatic', 'range'")
    width: int | None = Field(
        default=None, description="Width in pixels, 1-2147483647 (fixed)"
    )
    height: int | None = Field(
        default=None, description="Height in pixels, 1-2147483647 (fixed)"
    )
    min_width: int | None = Field(
        default=None, description="Min width, 1-2147483647 (range)"
    )
    max_width: int | None = Field(
        default=None, description="Max width, 1-2147483647 (range)"
    )
    min_height: int | None = Field(
        default=None, description="Min height, 1-2147483647 (range)"
    )
    max_height: int | None = Field(
        default=None, description="Max height, 1-2147483647 (range)"
    )


@mcp.tool(
    name="tableau_set_dashboard_size",
    description="Set the dashboard size mode: fixed (specific pixels), automatic (fits window), or range (min/max bounds).",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_dashboard_size(params: SetDashboardDeviceInput) -> str:
    """Set a dashboard's size mode to fixed, automatic or range.

    Returns:
        One line with the resulting size mode; a fixed size with both sides, since a
        side not given keeps its value. A range has exactly the bounds given, so its
        reply lists none.

    Raises:
        ToolFailure: If the dashboard is not found, the size type is unknown, or a
            range has no bound, half a minimum or maximum (a width without its
            height, or the reverse) or a minimum above its maximum; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    size = _dashboard_size(db)

    st = params.size_type.lower()
    if st == "fixed":
        _check_dashboard_size("width", params.width)
        _check_dashboard_size("height", params.height)
        w, h = _set_fixed_size(size, params.width, params.height)
        desc = f"fixed {w}×{h}"
    elif st == "automatic":
        # Remove fixed constraints
        for attr in ["maxheight", "maxwidth", "minheight", "minwidth"]:
            if attr in size.attrib:
                del size.attrib[attr]
        size.set("sizing-mode", "automatic")
        desc = "automatic"
    elif st == "range":
        _check_dashboard_size("min_width", params.min_width)
        _check_dashboard_size("max_width", params.max_width)
        _check_dashboard_size("min_height", params.min_height)
        _check_dashboard_size("max_height", params.max_height)
        bounds = {
            "minwidth": params.min_width,
            "maxwidth": params.max_width,
            "minheight": params.min_height,
            "maxheight": params.max_height,
        }
        given = {k: v for k, v in bounds.items() if v is not None}
        if not given:
            raise ToolFailure(
                "range needs at least one of min_width, max_width,"
                " min_height, max_height."
            )
        # Half a bound makes Tableau fail to show the dashboard.
        for a, b in (("min_width", "min_height"), ("max_width", "max_height")):
            pair = [n for n in (a, b) if getattr(params, n) is not None]
            if len(pair) == 1:
                missing = b if pair == [a] else a
                raise ToolFailure(
                    f"range needs {a} and {b} together; {missing} is missing."
                )
        for lo, hi in (("minwidth", "maxwidth"), ("minheight", "maxheight")):
            if lo in given and hi in given and given[lo] > given[hi]:
                raise ToolFailure(f"{lo} must not exceed {hi}.")
        # Bounds not given are dropped so no old fixed or range value lingers.
        for key in bounds:
            if key in size.attrib:
                del size.attrib[key]
        for key, value in given.items():
            size.set(key, str(value))
        size.set("sizing-mode", "range")
        desc = "range"
    else:
        raise ToolFailure("size_type must be 'fixed', 'automatic', or 'range'.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Set size of '{db.get('name', params.dashboard_name)}' to {desc}.",
        _resize_note(db),
    )
