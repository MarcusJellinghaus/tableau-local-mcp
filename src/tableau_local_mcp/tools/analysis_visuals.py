"""MCP tool that analyses the visual configuration of worksheets and dashboards."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.action_xml import _workbook_actions
from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_layout_xml import (
    _format_dashboard_overview,
    _format_zone_block,
    _read_dashboard,
)
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.reply_stop import _fit, _fits, _stop_line
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.worksheet_view import (
    _analyze_worksheet,
    _detail_block,
    _overview_line,
)


def _match(elems: list[etree._Element], name: str) -> list[etree._Element]:
    """Elements named name: exact matches if any, else stripped case-insensitive ones.

    Returns:
        The matching elements in document order; empty when none matches.
    """
    exact = [e for e in elems if e.get("name") == name]
    return exact or [
        e for e in elems if e.get("name", "").strip().lower() == name.lower()
    ]


def _format_visual_analysis(
    root: etree._Element,
    worksheets: list[etree._Element],
    dashboards: list[etree._Element],
    *,
    hint: str = "",
) -> str:
    """Write the overview of the workbook, or the details of the sheets asked for.

    Args:
        root: The workbook.
        worksheets: The worksheets to show.
        dashboards: The dashboards and stories to show.
        hint: The names the call was given, as the closing line of a cut reply
            names them; empty for the overview.

    Returns:
        Without ``hint``: one line per worksheet, one per dashboard and the action
        count, the groups set apart by a blank line. With ``hint``: one detail block
        per worksheet, then one zone block per dashboard, set apart by a blank line.
    """
    instances = _instance_columns(root)
    infos = [_analyze_worksheet(ws, instances) for ws in worksheets]
    if hint:
        blocks = [
            _detail_block(root, info, info.get("measure_values", [])) for info in infos
        ]
        blocks += [_format_zone_block(_read_dashboard(root, db)) for db in dashboards]
        return _fit(blocks, sep="\n\n", hint=hint)

    groups = [
        [_overview_line(root, info, instances) for info in infos],
        [_format_dashboard_overview(_read_dashboard(root, db)) for db in dashboards],
    ]
    actions = len(_workbook_actions(root))
    tail = f"{actions} actions: see tableau_list_actions" if actions else ""
    if not any(groups) and not tail:
        return "No worksheets, dashboards or actions."
    return _fit_overview(groups, tail, "worksheet_name or dashboard_name")


def _fit_overview(groups: list[list[str]], tail: str, hint: str) -> str:
    """Write the overview groups and the closing summary, cut at the stopping point.

    The groups keep their order, each set apart by a blank line, the summary last.
    Once cut, the smallest group is filled first, so a long worksheet list cannot
    hide the dashboards; the summary is always shown and not counted.

    Args:
        groups: The worksheet lines and the dashboard lines.
        tail: The action count line, or "" without actions.
        hint: The parameters that narrow the reply, named in the closing line.

    Returns:
        The reply, ending in ``N of M shown, filter by <hint>`` when cut, M
        counting worksheets and dashboards.
    """
    order = sorted(range(len(groups)), key=lambda i: len(groups[i]))
    total = sum(len(group) for group in groups)

    def render(shown: int | None) -> str:
        kept = groups
        if shown is not None:
            kept = [[] for _ in groups]
            left = shown
            for i in order:
                kept[i] = groups[i][:left]
                left -= len(kept[i])
        blocks = ["\n".join(group) for group in kept if group]
        text = "\n\n".join(blocks + ([tail] if tail else []))
        return text if shown is None else f"{text}\n{_stop_line(shown, total, hint)}"

    full = render(None)
    if _fits(full) or total <= 1:
        return full
    # The first line is always shown whole; more lines never make the reply shorter.
    low, high = 1, total - 1
    while low < high:
        mid = (low + high + 1) // 2
        if _fits(render(mid)):
            low = mid
        else:
            high = mid - 1
    return render(low)


class AnalyzeVisualsInput(BaseModel):
    """Input for analyzing visual configuration of worksheets and dashboards."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    worksheet_name: str | None = Field(
        default=None,
        description=(
            "Show only this worksheet. If omitted, all worksheets,"
            " unless dashboard_name is given."
        ),
    )
    dashboard_name: str | None = Field(
        default=None,
        description=(
            "Show this dashboard's or story's zones with ids and positions."
            " If omitted, one line per dashboard, unless worksheet_name is given."
        ),
    )


@mcp.tool(
    name="tableau_analyze_visuals",
    annotations=ToolAnnotations(
        title="Analyze Worksheet & Dashboard Visual Configuration",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_analyze_visuals(params: AnalyzeVisualsInput) -> str:
    """Analyze the visual configuration of worksheets and dashboards in a Tableau workbook.

    Without a name: one line per worksheet and per dashboard, and the action
    count. With worksheet_name: its details, fields in short form
    (``sum:Amount:qk``) that other tools take, and reference line ids. With
    dashboard_name: its zones as ``id kind name x,y w×h``; the ids work in
    tableau_set_dashboard_layout and tableau_modify_dashboard.

    This is a read-only analysis tool — it does not modify the workbook.

    Args:
        params: Contains filepath and optional worksheet_name/dashboard_name
            to filter the analysis to specific sheets.

    Returns:
        str: The overview lines, or the details of the named sheets.

    Raises:
        ToolFailure: If the named worksheet or dashboard is missing; the message says
            why.
    """
    root = _parse_workbook(params.filepath).getroot()
    ws_name, db_name = params.worksheet_name, params.dashboard_name

    # Direct children only: a story holds nested <worksheet> and <dashboard>
    worksheets = root.findall("./worksheets/worksheet")
    dashboards = root.findall("./dashboards/dashboard")
    sel_ws = _match(worksheets, ws_name) if ws_name else worksheets
    if ws_name and not sel_ws:
        available = ", ".join(ws.get("name", "?") for ws in worksheets)
        raise ToolFailure(f"Worksheet '{ws_name}' not found. Available: {available}")
    sel_db = _match(dashboards, db_name) if db_name else dashboards
    if db_name and not sel_db:
        available = ", ".join(db.get("name", "?") for db in dashboards)
        raise ToolFailure(f"Dashboard '{db_name}' not found. Available: {available}")

    if not ws_name and not db_name:
        return _format_visual_analysis(root, sel_ws, sel_db)
    hint = " or ".join(
        param
        for param, given in (("worksheet_name", ws_name), ("dashboard_name", db_name))
        if given
    )
    return _format_visual_analysis(
        root, sel_ws if ws_name else [], sel_db if db_name else [], hint=hint
    )
