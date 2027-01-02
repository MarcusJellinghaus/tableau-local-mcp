"""MCP tool that lists the worksheet and datasource filters of a workbook."""

from collections.abc import Callable

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.bin_values import _bin_reader
from tableau_local_mcp.describe.sheets import _FilterValues, _read_filter
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.field_uses import _sheet_datasource
from tableau_local_mcp.filter_groups import _view_filters
from tableau_local_mcp.formula_text import _split_chain
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.reply_stop import _fit, _wrap
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.worksheet_view import _readable_ref, _short_ref
from tableau_local_mcp.xml_helpers import _ds_label


class ListFiltersInput(ToolInput):
    """Input for listing all filters in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    worksheet_name: str | None = Field(
        default=None,
        description="Optional: filter results to a specific worksheet.",
    )


def _count(number: int) -> str:
    """Write a number of values.

    Returns:
        ``1 value`` or ``N values``.
    """
    return f"{number} value" if number == 1 else f"{number} values"


def _filter_line(field: str, values: _FilterValues) -> str:
    """Write a filter for the overview, its value lists as counts.

    Returns:
        E.g. ``Region (categorical, 12 values)``.
    """
    parts = [values.kind]
    if values.included:
        parts.append(_count(len(values.included) + values.included_extra))
    if values.excluded:
        excluded = len(values.excluded) + values.excluded_extra
        parts.append(f"excludes {_count(excluded)}")
    parts += values.other
    return f"{field} ({', '.join(parts)})"


def _filter_details(field: str, values: _FilterValues) -> str:
    """Write a filter with every included and excluded value.

    Returns:
        ``field (kind)``, then the include and exclude lists and the other settings,
        one per line.
    """
    lines = [f"{field} ({values.kind})"]
    if values.included:
        lines += _wrap("include", values.included)
    if values.excluded:
        lines += _wrap("exclude", values.excluded)
    lines += values.other
    return "\n".join(lines)


def _sheet_details(
    root: etree._Element,
    ws: etree._Element,
    ds_items: list[tuple[str, str, etree._Element]],
) -> str:
    """Write the filters one worksheet sees, every value included.

    Args:
        root: The workbook.
        ws: The worksheet.
        ds_items: (datasource name, caption, filter) for every datasource filter.

    Returns:
        The filters of the datasources the sheet uses, then the sheet's own filters,
        set apart by a blank line; a line saying so when the sheet has none.
    """
    used = {d.get("datasource") for d in ws.findall(".//datasource-dependencies")}
    blocks = [
        f"datasource {caption}: "
        + _filter_details(
            _short_ref(ds_name, filt.get("column", "?"), []), _read_filter(filt)
        )
        for ds_name, caption, filt in ds_items
        if ds_name in used
    ]
    own = _sheet_datasource(root, ws)
    own_ds = own.get("name", "") if own is not None else ""
    sheet = ws.get("name", "unnamed")
    filters = _view_filters(ws)
    blocks += [
        f"{sheet}: "
        + _filter_details(
            _short_ref(own_ds, filt.get("column", "?"), []),
            _read_filter(filt, _bin_reader(root, own, ws, filt.get("column", "?"))),
        )
        for filt in filters
    ]
    if not filters:
        blocks.append(f"{sheet} has no filters.")
    # No hint: worksheet_name is already given, nothing narrows the reply further.
    return _fit(blocks, sep="\n\n")


@mcp.tool(
    annotations=ToolAnnotations(
        title="List All Filters",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_filters(params: ListFiltersInput) -> str:
    """List the worksheet and datasource filters of a workbook.

    Without worksheet_name: one line per filter, its owner, field, class and the
    number of included or excluded values. With worksheet_name: that sheet's
    filters and those of the datasources it uses, with every value.

    Args:
        params: Contains file_path and optional worksheet_name to narrow scope.

    Returns:
        str: One line per filter, or the named sheet's filters in full.

    Raises:
        ToolFailure: If the named worksheet is not found; the message says why.
    """
    root = _parse_workbook(params.file_path).getroot()

    ds_items = [
        (ds.get("name", ""), _ds_label(ds), filt)
        for ds in root.findall("./datasources/datasource")
        if ds.get("name", "") != "Parameters"
        for filt in ds.findall("./filter")
    ]
    # Direct children only: a story holds nested copies of its sheets
    worksheets = root.findall("./worksheets/worksheet")

    if params.worksheet_name:
        wanted = params.worksheet_name.lower()
        chosen = [ws for ws in worksheets if ws.get("name", "").lower() == wanted]
        if not chosen:
            available = [ws.get("name", "?") for ws in worksheets]
            raise ToolFailure(
                f"Worksheet '{params.worksheet_name}' not found. "
                f"Available: {', '.join(available)}"
            )
        return _sheet_details(root, chosen[0], ds_items)

    instances = _instance_columns(root)

    def line(
        owner: str,
        filt: etree._Element,
        ds_name: str = "",
        start: Callable[[str], str] | None = None,
    ) -> str:
        column = filt.get("column", "?")
        # A datasource filter names its column without the datasource part.
        if ds_name and column.startswith("[") and _split_chain(column) is None:
            column = f"[{ds_name}].{column}"
        field = _readable_ref(root, column, instances, [])
        return f"{owner}: {_filter_line(field, _read_filter(filt, start))}"

    lines = [
        line(f"datasource {caption}", filt, ds_name)
        for ds_name, caption, filt in ds_items
    ]
    for ws in worksheets:
        own = _sheet_datasource(root, ws)
        lines += [
            line(
                ws.get("name", "unnamed"),
                filt,
                start=_bin_reader(root, own, ws, filt.get("column", "?")),
            )
            for filt in _view_filters(ws)
        ]
    if not lines:
        return "No filters found in this workbook."
    return _fit(lines, head=f"{len(lines)} filters", hint="worksheet_name")
