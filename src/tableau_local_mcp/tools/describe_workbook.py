"""MCP tool that describes a workbook: an overview, or the details of a sheet or dashboard."""

import zipfile
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.action_describe import _describe_action
from tableau_local_mcp.action_xml import _dashboard_sheets, _workbook_actions
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_fits import _dashboard_fits, _fit_word
from tableau_local_mcp.dashboard_layout_xml import (
    _format_zone_block,
    _read_dashboard,
    _runs_text,
)
from tableau_local_mcp.dashboard_xml import _has_title_zone
from tableau_local_mcp.data_source_info import DataSourceInfo, _read_datasource
from tableau_local_mcp.describe.data_sources import (
    _PARAMETERS,
    _calc_columns,
    _connection_text,
    _datasource_names,
    _read_fields,
    _read_head,
)
from tableau_local_mcp.describe.sheets import _sheet_settings
from tableau_local_mcp.field_reading import (
    _chains,
    _field_names,
    _instance_columns,
    _resolve_chain,
)
from tableau_local_mcp.field_uses import _measure_values, _sheet_datasource
from tableau_local_mcp.filter_groups import _shared_sheets, _view_filters
from tableau_local_mcp.formula_fields import _is_calculated_field
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _count
from tableau_local_mcp.reply_stop import _fit, _fits, _quoted, _stop_line, _wrap
from tableau_local_mcp.state import context
from tableau_local_mcp.workbook_io import (
    _UNREADABLE,
    _check_path,
    _file_stamp,
    _parse_workbook,
)
from tableau_local_mcp.worksheet_view import (
    _analyze_worksheet,
    _detail_block,
    _encodings,
    _overview_line,
    _short_ref,
)
from tableau_local_mcp.worksheet_xml import _find_worksheet_window, _is_hidden
from tableau_local_mcp.xml_helpers import _ds_label, _field_caption
from tableau_local_mcp.xml_order import _zone_kind

# _describe_action's activation -> the word of an action phrase
_ACTIVATIONS = {"on-select": "click", "on-hover": "hover", "menu": "menu"}

# _describe_action's type -> what the action does, in an action phrase
_VERBS = {
    "filter": "filters",
    "highlight": "highlights",
    "url": "opens a link",
    "go-to-sheet": "goes to",
    "parameter": "sets a parameter",
    "set": "changes a set",
}

# Files of a .twbx named in the overview before the rest is only counted
_FILES_SHOWN = 20


def _match(elems: list[etree._Element], name: str) -> list[etree._Element]:
    """Elements named name: exact matches if any, else stripped case-insensitive ones.

    Returns:
        The matching elements in document order; empty when none matches.
    """
    exact = [e for e in elems if e.get("name") == name]
    return exact or [
        e for e in elems if e.get("name", "").strip().lower() == name.lower()
    ]


def _fit_overview(groups: list[list[str]], tail: str, hint: str, head: str = "") -> str:
    """Write the head, the overview groups and the closing summary, cut at the stopping point.

    The head comes first and the groups keep their order, each set apart by a blank
    line, the summary last. Once cut, the smallest group is filled first, so a long
    worksheet list cannot hide the dashboards; head and summary are always shown and
    not counted.

    Args:
        groups: The dashboard lines and the worksheet lines.
        tail: The count line, or "" without one.
        hint: The parameters that narrow the reply, named in the closing line.
        head: Lines shown before the groups, or "" without any.

    Returns:
        The reply, ending in ``N of M shown, filter by <hint>`` when cut, M
        counting the lines of the groups.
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
        blocks = [head] if head else []
        blocks += ["\n".join(group) for group in kept if group]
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


def _datasource_lines(info: DataSourceInfo) -> list[str]:
    """Return the overview lines of one datasource.

    One connection is shown on the datasource's line; several get an indented line
    each below it.

    Returns:
        The datasource's line, then one line per connection if it has several.
    """
    label = (
        f"{info.caption} ({info.name})"
        if info.caption and info.caption != info.name
        else info.name
    )
    texts = [_connection_text(c) for c in info.connections]
    parts = list(texts) if len(texts) == 1 else []
    if info.extract is False:
        parts.append("extract switched off")
    elif info.extract:
        parts.append("with extract" if texts else "extract only")
    elif not texts:
        parts.append("no connection")
    if n := info.calculated_fields:
        parts.append(f"{n} calculated field" + ("s" if n > 1 else ""))
    nested = ["  " + t for t in texts] if len(texts) > 1 else []
    return [f"{label}: {', '.join(parts)}".rstrip(), *nested]


def _head_lines(root: etree._Element) -> list[str]:
    """Return the release line and the lines of each datasource but Parameters.

    Returns:
        ``Saved by Tableau <build> (file format <version>)``, or ``File format
        <version>`` without a build, then the datasource lines.
    """
    head = _read_head(root)
    lines = [
        f"Saved by Tableau {head.build} (file format {head.file_format})"
        if head.build
        else f"File format {head.file_format}"
    ]
    for ds in head.datasources:
        lines += _datasource_lines(_read_datasource(ds))
    return lines


def _listed(names: list[str]) -> str:
    """Join names with commas, quoting a name that holds one.

    Returns:
        The joined names.
    """
    return ", ".join(_quoted(name) for name in names)


def _action_phrase(desc: dict[str, Any]) -> str:
    """Say what an action does in a few words.

    Returns:
        ``<click|hover|menu> on <sources> <does> <targets>``; a part the action
        lacks is left out.
    """
    activation = desc["activation"] or "on-select"
    parts = [_ACTIVATIONS.get(activation, activation)]
    if desc["sources"]:
        parts.append(f"on {_listed(desc['sources'])}")
    parts.append(_VERBS.get(desc["type"], desc["type"] or "acts"))
    if desc["targets"]:
        parts.append(_listed(desc["targets"]))
    return " ".join(parts)


def _board_actions(
    root: etree._Element, db: etree._Element, descs: list[dict[str, Any]]
) -> list[str]:
    """Return the phrases of the actions that belong to a dashboard.

    An action belongs to it when one of its sources is the dashboard or one of its
    sheets.

    Returns:
        The action phrases, in action order.
    """
    own = {db.get("name", ""), *_dashboard_sheets(root, db)}
    return [_action_phrase(d) for d in descs if own & set(d["sources"])]


def _shown_sheets(root: etree._Element, db: etree._Element) -> list[str]:
    """List the sheets a dashboard or story shows.

    A story shows what its story points capture, a sheet or a dashboard; their
    copies of sheets have zones of their own, which are not the story's.

    Returns:
        The names in board order, without duplicates.
    """
    if db.get("type") != "storyboard":
        return _dashboard_sheets(root, db)
    captured = (p.get("captured-sheet") for p in db.iter("story-point"))
    return list(dict.fromkeys(name for name in captured if name))


def _dashboard_line(
    root: etree._Element, db: etree._Element, descs: list[dict[str, Any]]
) -> str:
    """Write one dashboard or story as its overview line.

    Returns:
        ``Dashboard <name> "<title>", <size>: <sheets>; filter <fields>; <actions>``;
        the title only with a title zone and text, a part without content left out.
    """
    layout = _read_dashboard(root, db)
    kind = "Story" if layout.is_story else "Dashboard"
    title = _runs_text(db.find("layout-options/title")) if _has_title_zone(db) else ""
    head = f"{kind} {layout.name}" + (f' "{title}"' if title else "")
    head += f", {layout.size}"
    parts: list[str] = []
    if sheets := _shown_sheets(root, db):
        parts.append(_listed(sheets))
    zones = None if layout.is_story else db.find("zones")
    filters = list(
        dict.fromkeys(
            _field_caption(root, zone.get("param", ""))
            for zone in ([] if zones is None else zones.iter("zone"))
            if _zone_kind(zone) == "filter"
        )
    )
    if filters:
        parts.append(f"filter {_listed(filters)}")
    parts += _board_actions(root, db, descs)
    return f"{head}: {'; '.join(parts)}" if parts else head


def _sheet_line(
    root: etree._Element,
    ws: etree._Element,
    info: dict[str, Any],
    instances: dict[tuple[str, str], tuple[str, str]],
    hidden: set[str],
    labels: dict[str, str],
) -> str:
    """Write one worksheet as its overview line.

    After the name, in parentheses: ``hidden``, and ``datasource <label>`` when
    ``labels`` is given (the workbook has several datasources).

    Returns:
        The line of ``_overview_line``, with those parts after the name.
    """
    extras = ["hidden"] if ws.get("name", "") in hidden else []
    ds = _sheet_datasource(root, ws) if labels else None
    if ds is not None:
        extras.append(f"datasource {labels.get(ds.get('name', ''), _ds_label(ds))}")
    if extras:
        info = {**info, "name": f"{info['name']} ({', '.join(extras)})"}
    return _overview_line(root, info, instances)


def _count_line(root: etree._Element) -> str:
    """Count the fields of all datasources but Parameters, and the parameters.

    Returns:
        ``N fields, K of them calculated; P parameters``; the calculated and the
        parameter part are left out when 0.
    """
    own = _read_head(root).datasources
    fields = sum(len(_read_fields(ds)) for ds in own)
    text = f"{fields} field" + ("" if fields == 1 else "s")
    # Counted as the datasource lines count them, also for a column without a role
    if calculated := sum(len(_calc_columns(ds)) for ds in own):
        text += f", {calculated} of them calculated"
    parameters = sum(
        len(ds.findall("column"))
        for ds in root.findall("./datasources/datasource")
        if ds.get("name") == _PARAMETERS
    )
    if parameters:
        text += f"; {_count(parameters, 'parameter')}"
    return text


def _package_line(key: str) -> str:
    """Name the files inside a .twbx with their sizes.

    The file on disk is listed only while it is the one the workbook was read from:
    with unsaved edits in memory it may have changed or be gone since.

    Args:
        key: The cache key, from `_check_path`, of a parsed workbook.

    Returns:
        ``Files in the .twbx: <name> (<size> bytes), …``; "" for a .twb, and for a
        .twbx that changed since it was read or can't be read.
    """
    if not key.lower().endswith(".twbx"):
        return ""
    if _file_stamp(key) != context.disk_state[key][0]:
        return ""
    try:
        with zipfile.ZipFile(key) as archive:
            infos = [info for info in archive.infolist() if not info.is_dir()]
    except _UNREADABLE:
        return ""
    items = [
        f"{_quoted(info.filename)} ({info.file_size:,} bytes)"
        for info in infos[:_FILES_SHOWN]
    ]
    if more := len(infos) - len(items):
        items.append(f"and {more} more")
    return f"Files in the .twbx: {', '.join(items)}"


def _overview(root: etree._Element, package: str) -> str:
    """Write the overview of the workbook.

    Args:
        root: The workbook element.
        package: The line naming the files of a .twbx, or "" without one.

    Returns:
        The head (release, datasources and files), one line per dashboard, one per
        worksheet and the count line, set apart by blank lines.
    """
    instances = _instance_columns(root)
    # Direct children only: a story holds nested <worksheet> and <dashboard>
    worksheets = root.findall("./worksheets/worksheet")
    dashboards = root.findall("./dashboards/dashboard")
    descs = [_describe_action(root, a) for a in _workbook_actions(root)]
    hidden = {
        w.get("name", "")
        for w in root.findall("./windows/window[@class='worksheet']")
        if _is_hidden(w)
    }
    own = _read_head(root).datasources
    labels = _datasource_names(root) if len(own) > 1 else {}
    groups = [
        [_dashboard_line(root, db, descs) for db in dashboards],
        [
            _sheet_line(
                root, ws, _analyze_worksheet(ws, instances), instances, hidden, labels
            )
            for ws in worksheets
        ],
    ]
    head = "\n".join(_head_lines(root) + ([package] if package else []))
    tail = _count_line(root)
    if not any(groups):
        return "\n\n".join([head, "No worksheets, dashboards or actions.", tail])
    return _fit_overview(groups, tail, "sheet_name", head=head)


def _shared_line(root: etree._Element, ws: etree._Element) -> str:
    """Name the worksheet's filters that other worksheets share, with those sheets.

    Returns:
        ``shared filters: <field> with <sheet>, …; …``, or "" without a shared one.
    """
    parts = []
    for filt in _view_filters(ws):
        if sheets := _shared_sheets(root, ws, filt):
            field = _quoted(_field_caption(root, filt.get("column", "")))
            parts.append(f"{field} with {_listed(sheets)}")
    return f"shared filters: {'; '.join(parts)}" if parts else ""


def _settings_lines(
    root: etree._Element, ws: etree._Element, info: dict[str, Any]
) -> list[str]:
    """Write the settings of a worksheet that the details block does not show.

    Returns:
        One ``label: value`` line per setting, fields in short form; [] for a sheet
        without a view or without such settings.
    """
    if "note" in info:
        return []
    own = info.get("own_ds", "")
    measures = info.get("measure_values", [])

    def short(chain: str) -> str:
        return _short_ref(own, chain, measures)

    return [f"{label}: {value}" for label, value in _sheet_settings(root, ws, short)]


def _board_lines(root: etree._Element, name: str) -> list[str]:
    """Name the dashboards and stories that show a worksheet.

    Returns:
        The ``dashboards`` lines, ``dashboards: none`` without one, then the
        ``stories`` lines when a story point shows the sheet itself.
    """
    dashboards: list[str] = []
    stories: list[str] = []
    for db in root.findall("./dashboards/dashboard"):
        if name in _shown_sheets(root, db):
            boards = stories if db.get("type") == "storyboard" else dashboards
            boards.append(db.get("name", ""))
    lines = _wrap("dashboards", dashboards) if dashboards else ["dashboards: none"]
    return lines + (_wrap("stories", stories) if stories else [])


def _calculated_lines(
    root: etree._Element,
    ws: etree._Element,
    info: dict[str, Any],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> list[str]:
    """Name the calculated fields placed on a worksheet.

    Only placed fields count: shelves, mark properties, filters, sorts and Measure
    Values. ``datasource-dependencies`` is not read, as it keeps replaced fields.

    Returns:
        The ``calculated fields`` lines, each label ``Caption (InternalName)``, the
        last one ending in how to read a formula; [] without a calculated field.
    """
    shelf_sorts = ws.findall("./table/view/shelf-sorts/shelf-sort-v2")
    texts = [
        *(info.get(key, "") for key in ("rows_shelf", "columns_shelf", "pages_shelf")),
        *(chain for _, chains in _encodings(info) for chain in chains),
        *(filt["column"] for filt in info.get("filters", [])),
        *(sort[key] for sort in info.get("sorts", []) for key in ("column", "using")),
        *(
            sort.get(key, "")
            for sort in shelf_sorts
            for key in ("measure-to-sort-by", "dimension-to-sort")
        ),
    ]
    tops = {ds.get("name", ""): ds for ds in root.findall("./datasources/datasource")}
    own = _sheet_datasource(root, ws)
    chains = [(c, own) for text in texts for c in _chains(text, formula=False)]
    chains += [(inst, tops.get(ds)) for ds, inst in _measure_values(root, ws)]
    names = _field_names(root)
    labels: dict[tuple[str, str], str] = {}
    for chain, ds in chains:
        found = _resolve_chain(root, chain, ds, names, instances)
        if found is None or found[0] == _PARAMETERS or found[2] == "set":
            continue
        top = tops[found[0]]
        for column in top.findall("column"):
            if column.get("name") == found[1] and _is_calculated_field(top, column):
                name = _unbracket(found[1])
                caption = column.get("caption", "")
                labels[found[0], found[1]] = (
                    f"{caption} ({name})" if caption and caption != name else name
                )
    if not labels:
        return []
    lines = _wrap("calculated fields", list(labels.values()))
    lines[-1] += "; formula: list_fields with field_name"
    return lines


def _details(
    root: etree._Element,
    worksheets: list[etree._Element],
    dashboards: list[etree._Element],
) -> str:
    """Write the details of the named worksheets and dashboards.

    Returns:
        One block per worksheet, then one per dashboard, set apart by a blank line.
    """
    instances = _instance_columns(root)
    blocks = []
    for ws in worksheets:
        info = _analyze_worksheet(ws, instances)
        lines = [_detail_block(root, info, info.get("measure_values", []))]
        lines += _settings_lines(root, ws, info)
        if shared := _shared_line(root, ws):
            lines.append(shared)
        window = _find_worksheet_window(root, ws.get("name", ""))
        if window is not None and (fit := _fit_word(window.find("viewpoint"))):
            lines.append(f"fit in its own tab: {fit}")
        lines += _board_lines(root, ws.get("name", ""))
        lines += _calculated_lines(root, ws, info, instances)
        blocks.append("\n".join(lines))
    descs = [_describe_action(root, a) for a in _workbook_actions(root)]
    for db in dashboards:
        fits = _dashboard_fits(root, db.get("name", ""))
        block = _format_zone_block(_read_dashboard(root, db), fits)
        phrases = _board_actions(root, db, descs)
        if phrases:
            block += "\nactions:\n" + "\n".join(f"  {p}" for p in phrases)
        blocks.append(block)
    return _fit(blocks, sep="\n\n", hint="sheet_name")


class DescribeWorkbookInput(ToolInput):
    """Input for describing a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    sheet_name: str | None = Field(
        default=None,
        description=(
            "A worksheet, dashboard or story to show in detail. If omitted, an overview."
        ),
    )


@mcp.tool(
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True),
)
async def describe_workbook(params: DescribeWorkbookInput) -> str:
    """Start here.

    Shows what is in a workbook: the names of all data sources, worksheets, dashboards
    and stories. Other tools need these names. With `sheet_name`: one sheet in detail. For
    fields, parameters and sets, use `list_fields`, `list_parameters` and `list_sets`.

    Reads a .twb or .twbx. Without sheet_name also: the Tableau release, each data
    source's connections and extract, the files in a .twbx, each dashboard's or story's
    title, size, sheets, filter cards and actions, each worksheet's fields, mark, mark
    properties and filters (hidden, and its data source when there are several), and the
    number of fields, calculated fields and parameters. A worksheet's details are: its
    fields in short form (``sum:Amount:qk``) that other tools take, manual sort
    orders, reference line ids and labels, axis titles and fixed ranges, legends,
    compute using, shared filters, the fit of its own tab, the dashboards and stories
    that show it, its calculated fields; a dashboard's items as ``id kind name x,y w×h``
    (the ids work in modify_dashboard_item and remove_dashboard_item), each sheet's
    fit there, and its actions. A worksheet and a dashboard of one name are both
    shown. Secrets of connections are never shown.

    Returns:
        The overview lines, or the details of the named sheets.

    Raises:
        ToolFailure: If no worksheet, dashboard or story has the name; the message
            lists them.
    """
    root = _parse_workbook(params.file_path).getroot()
    if not params.sheet_name:
        return _overview(root, _package_line(_check_path(params.file_path)))
    worksheets = root.findall("./worksheets/worksheet")
    dashboards = root.findall("./dashboards/dashboard")
    sel_ws = _match(worksheets, params.sheet_name)
    sel_db = _match(dashboards, params.sheet_name)
    if not sel_ws and not sel_db:
        ws_names = _listed([w.get("name", "?") for w in worksheets]) or "none"
        db_names = _listed([d.get("name", "?") for d in dashboards]) or "none"
        raise ToolFailure(
            f"'{params.sheet_name}' is no worksheet, dashboard or story."
            f" Worksheets: {ws_names}; dashboards: {db_names}"
        )
    return _details(root, sel_ws, sel_db)
