"""MCP tool that lists where a field, parameter or set is used across a workbook."""

import difflib

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.field_lookup import _sets
from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _find_uses, _Use
from tableau_local_mcp.formula_fields import _PARAMETERS, _Field, _match
from tableau_local_mcp.formula_text import _escape_name, _unbracket
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.reply_stop import _fit
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.xml_helpers import _ds_label

# Kinds whose uses are listed with their places and a count; then the datasource fields
# that use the target, by name only; then the workbook itself
_PLACE_KINDS = ("sheet", "dashboard", "story", "datasource", "action")
_FIELD_KINDS = ("formula", "bin", "group", "set", "parameter", "field")

_PLURALS = {"story": "stories"}

# Places listed before the others of a sheet, which follow in file order
_SHELVES = ("rows", "columns", "pages")


class ListFieldDependenciesInput(ToolInput):
    """Input for listing the uses of a field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    field_name: str = Field(
        ...,
        description="Field, parameter or set; caption or internal name.",
        min_length=1,
    )
    data_source_name: str | None = Field(
        default=None,
        description="Datasource of the field. If omitted, every datasource that has it.",
    )


def _plural(kind: str, count: int = 2) -> str:
    """Return a kind in the singular for one, else in the plural.

    Returns:
        ``sheet``, ``sheets``, ``stories``, ...
    """
    if count == 1:
        return kind
    return _PLURALS.get(kind, kind + "s")


def _datasources(
    root: etree._Element, data_source_name: str | None
) -> list[etree._Element]:
    """Return the top-level datasources to search, Parameters included.

    Returns:
        Every top-level datasource, or the one ``data_source_name`` names by internal
        name or caption, ignoring case.

    Raises:
        ToolFailure: If no datasource has that name.
    """
    tops = root.findall("./datasources/datasource")
    if data_source_name is None:
        return tops
    wanted = data_source_name.lower()
    kept = [
        ds
        for ds in tops
        if wanted in (ds.get("name", "").lower(), ds.get("caption", "").lower())
    ]
    if not kept:
        names = ", ".join(_ds_label(ds) for ds in tops)
        raise ToolFailure(
            f"Datasource '{data_source_name}' not found. Available: {names}"
        )
    return kept


def _is_field_and_set(hits: list[_Field]) -> bool:
    """Tell whether two hits are a field and a group that share the internal name.

    Returns:
        True for one column and one group of the same internal name.
    """
    tags = sorted(hit.elem.tag == "group" for hit in hits)
    return tags == [False, True] and hits[0].name == hits[1].name


def _targets(
    root: etree._Element, field_name: str, data_source_name: str | None
) -> list[tuple[etree._Element, etree._Element]]:
    """Return the fields, parameters and sets a name stands for.

    The name is matched as given, then bracketed, in each datasource; a datasource may
    hold one hit, or one field and one set of the same internal name.

    Returns:
        (datasource, element) per hit, in file order.

    Raises:
        ToolFailure: If the datasource is unknown, the name is ambiguous within one
            datasource, or no datasource has it.
    """
    targets: list[tuple[etree._Element, etree._Element]] = []
    captions: list[str] = []
    for ds in _datasources(root, data_source_name):
        fields = _all_fields(ds)
        captions.extend(f.caption for f in fields)
        hits = _match(fields, field_name) or _match(fields, _escape_name(field_name))
        if len(hits) > 1 and not (len(hits) == 2 and _is_field_and_set(hits)):
            names = ", ".join(hit.name for hit in hits)
            raise ToolFailure(
                f"Several fields of datasource '{_ds_label(ds)}' are named "
                f"'{field_name}': {names}. Pass the internal name."
            )
        targets.extend((ds, hit.elem) for hit in hits)
    if not targets:
        message = f"Unknown field '{field_name}'."
        similar = difflib.get_close_matches(
            _unbracket(field_name), list(dict.fromkeys(captions))
        )
        if similar:
            message += f" Similar fields: {', '.join(similar)}."
        raise ToolFailure(
            f"{message} list_fields, list_parameters and list_sets show the names."
        )
    return targets


def _use_lines(direct: list[_Use]) -> list[str]:
    """Return the lines of the direct uses: per kind, the names that share their places.

    Returns:
        ``rows, filter (2 sheets): P, Q``, ``formulas: Net2``, ``filter (workbook)``.
    """
    places: dict[tuple[str, str], list[str]] = {}
    for use in direct:
        found = places.setdefault((use.kind, use.name), [])
        if use.place not in found:
            found.append(use.place)
    for found in places.values():
        found.sort(key=lambda place: place not in _SHELVES)
    kinds = list(dict.fromkeys(use.kind for use in direct))
    order = [k for k in (*_PLACE_KINDS, *_FIELD_KINDS) if k in kinds]
    order += [k for k in kinds if k not in order]
    lines: list[str] = []
    for kind in order:
        groups: dict[tuple[str, ...], list[str]] = {}
        for (use_kind, name), use_places in places.items():
            if use_kind == kind:
                groups.setdefault(tuple(use_places), []).append(name)
        for group_places, names in groups.items():
            where = ", ".join(group_places)
            if kind in _FIELD_KINDS:
                lines.append(f"{_plural(kind)}: {', '.join(names)}")
            elif kind == "workbook":
                lines.append(f"{where} (workbook)")
            else:
                count = f"{len(names)} {_plural(kind, len(names))}"
                lines.append(f"{where} ({count}): {', '.join(names)}")
    return lines


def _indirect_line(uses: list[_Use]) -> str | None:
    """Return the line of the places reached through other fields only.

    A sheet, dashboard or other place the field is used in directly is left out.

    Returns:
        ``Also reached through formulas: sheet N2 (Net2)``, or None.
    """
    direct = {(u.kind, u.name) for u in uses if u.direct and u.role == "use"}
    reached: dict[tuple[str, str], list[str]] = {}
    for use in uses:
        if use.direct or (use.kind, use.name) in direct:
            continue
        vias = reached.setdefault((use.kind, use.name), [])
        if use.via not in vias:
            vias.append(use.via)
    if not reached:
        return None
    parts = [
        f"{kind} {name} ({', '.join(vias)})" if name else f"{kind} ({', '.join(vias)})"
        for (kind, name), vias in reached.items()
    ]
    return f"Also reached through formulas: {', '.join(parts)}"


def _format_block(ds: etree._Element, elem: etree._Element, uses: list[_Use]) -> str:
    """Return the reply part of one field, parameter or set.

    Returns:
        The count of the direct uses, their grouped lines, the places reached through
        other fields, what is stored for the field, and the folders it is in.
    """
    field = next(f for f in _all_fields(ds) if f.elem is elem)
    if ds.get("name") == _PARAMETERS:
        label = "Parameter "
    elif elem in _sets(ds):
        label = "Set "
    else:
        label = ""
    head = f"{label}{field.caption} {field.name} in {_ds_label(ds)}"
    direct = [u for u in uses if u.direct and u.role == "use"]
    if direct:
        count = len(direct)
        lines = [f"{head}: used in {count} {'place' if count == 1 else 'places'}"]
    else:
        lines = [f"No use found for {head}."]
    lines.extend(_use_lines(direct))
    indirect = _indirect_line(uses)
    if indirect is not None:
        lines.append(indirect)
    describes = [
        f"{u.place} on {u.name}" if u.kind == "sheet" else u.place
        for u in uses
        if u.role == "describes"
    ]
    if describes:
        lines.append(f"Also stored for it: {', '.join(dict.fromkeys(describes))}")
    organised = [f"{u.kind} {u.name}" for u in uses if u.role == "organised in"]
    if organised:
        lines.append(f"Organised in: {', '.join(dict.fromkeys(organised))}")
    return "\n".join(lines)


@mcp.tool(
    annotations=ToolAnnotations(
        title="Trace Field Dependencies",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_field_dependencies(params: ListFieldDependenciesInput) -> str:
    """List every place a field, parameter or set is used in a workbook.

    Finds shelves, mark properties, filters, sorts, Measure Values, titles and texts,
    formulas, bins, groups, sets, parameters, actions and dashboards, also the
    places reached through formulas that use it; only uses of that exact field.
    Not found: fields named in custom SQL (parameters there are found), other
    workbooks on a published datasource.

    Args:
        params: Workbook, field name and optional datasource.

    Returns:
        str: Per datasource that has the field, the places it is used in; a long
        reply ends after a complete datasource with "N of M shown".
    """
    root = _parse_workbook(params.file_path).getroot()
    targets = _targets(root, params.field_name, params.data_source_name)
    blocks = [
        _format_block(ds, elem, _find_uses(root, ds, elem)) for ds, elem in targets
    ]
    return _fit(blocks, sep="\n\n", hint="data_source_name")
