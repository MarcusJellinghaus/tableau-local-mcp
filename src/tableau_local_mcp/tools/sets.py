"""MCP tools that add, list, change and remove datasource sets."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.describe.data_sources import SetInfo, _read_sets
from tableau_local_mcp.field_lookup import _USER, _find_set, _sets
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.formula_fields import _check_new_field_name
from tableau_local_mcp.formula_text import _escape_name
from tableau_local_mcp.models_common import DataSourceInput, ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.reply_stop import _fit, _matches, _wrap
from tableau_local_mcp.set_xml import (
    _change_members,
    _listed,
    _names,
    _ranking_expression,
    _set_form,
    _values,
    _write_member,
)
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import _find_column_in_ds, _find_datasource
from tableau_local_mcp.xml_order import _insert_in_ds_order


class AddSetInput(ToolInput):
    """Input for adding a set to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(
        ...,
        description="Display name for the set (e.g., 'Top Customers')",
        min_length=1,
        max_length=200,
    )
    field_name: str = Field(
        ...,
        description="The dimension field to base the set on (e.g., 'State/Province', 'Customer Name')",
    )
    members: list[str] | None = Field(
        default=None,
        description="Explicit list of members for a manual set (e.g., ['California', 'New York'])",
    )
    top_n: int | None = Field(
        default=None, description="Number of top/bottom records (for Top N sets)", ge=1
    )
    top_direction: str = Field(
        default="top", description="'top' or 'bottom' (for Top N sets)"
    )
    top_by_field: str | None = Field(
        default=None,
        description="Measure field to rank by (for Top N sets, e.g., 'Sales')",
    )


def _check_unused_inputs(params: AddSetInput) -> None:
    """Reject members together with any Top N input.

    top_direction counts as given only as "bottom": "top" is the default.
    An empty list or text counts as not given.

    Raises:
        ToolFailure: If members come with a Top N input; the message names every
            given input.
    """
    top_n_inputs = {
        "top_n": params.top_n,
        "top_by_field": params.top_by_field,
        "top_direction": params.top_direction == "bottom",
    }
    names = [name for name, value in top_n_inputs.items() if value]
    if params.members and names:
        raise ToolFailure(
            f"{_listed(['members', *names])} can't be combined; give only one kind."
        )


@mcp.tool(
    annotations=tool_labels(
        read_only=False, destructive=False, idempotent=True, title="Add a Set"
    ),
)
async def add_set(params: AddSetInput) -> str:
    """Add a set to a datasource in a Tableau workbook.

    Supports manual sets (explicit member list) and Top N sets (top/bottom N
    by a measure). field_name and top_by_field are matched by caption or name,
    ignoring case; an aggregated calculation ranks as it is, any other measure by its
    SUM, text by COUNTD.
    members together with Top N inputs are an error.

    Args:
        params: Contains file_path, data_source_name, set_name, field_name,
            and either members (manual) or top_n/top_by_field (Top N).

    Returns:
        str: One line naming the new set.

    Raises:
        ToolFailure: If the inputs don't fit, a field is not found or the name is
            used; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    _check_unused_inputs(params)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    # Stripped like _check_new_field_name does, so " S " finds the set S
    set_name = params.set_name.strip()
    if set_name and _find_set(ds, set_name) is not None:
        raise ToolFailure(
            f"A set named '{set_name}' already exists in "
            f"'{ds_caption}'. To change it, use modify_set."
        )
    caption = _check_new_field_name(ds, set_name, ds_caption)

    if params.top_direction not in ("top", "bottom") and not (
        params.members and not params.top_direction
    ):
        raise ToolFailure(
            f"top_direction must be 'top' or 'bottom', not '{params.top_direction}'."
        )

    field_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
    if field_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
            f" {_FIELD_NAMES_HINT}"
        )
    level = field_col.get("name", "")

    by_col = None
    if params.top_n and params.top_by_field:
        by_col = _find_column_in_ds(ds, params.top_by_field, ignore_case=True)
        if by_col is None:
            raise ToolFailure(
                f"Field '{params.top_by_field}' not found in datasource '{ds_caption}'."
                f" {_FIELD_NAMES_HINT}"
            )

    group_elem = _insert_in_ds_order(ds, "group")
    group_elem.set("caption", caption)
    group_elem.set("name", _escape_name(caption))
    group_elem.set("name-style", "unqualified")
    group_elem.set(_USER + "ui-builder", "filter-group")

    if params.members:
        gf_union = etree.SubElement(group_elem, "groupfilter")
        gf_union.set("function", "union")
        gf_union.set(_USER + "ui-marker", "filter-group")

        members = list(dict.fromkeys(params.members))
        datatype = field_col.get("datatype", "string")
        for member_val in members:
            _write_member(gf_union, level, member_val, datatype)

    elif params.top_n and by_col is not None:
        expression = _ranking_expression(by_col)
        gf_end = etree.SubElement(
            group_elem,
            "groupfilter",
            count=str(params.top_n),
            end=params.top_direction,
            function="end",
            units="records",
        )
        gf_order = etree.SubElement(
            gf_end,
            "groupfilter",
            direction="DESC",
            expression=expression,
            function="order",
        )
        etree.SubElement(gf_order, "groupfilter", function="level-members", level=level)

    else:
        raise ToolFailure(
            "Provide either 'members' (for manual set) or 'top_n' + "
            "'top_by_field' (for Top N set)."
        )

    _store_workbook(params.file_path, tree)
    return _reply(f"Added set '{caption}'.")


class ListSetsInput(DataSourceInput):
    """Input for listing the sets of a datasource."""

    set_name: str | None = Field(
        default=None,
        description="Show details of the items whose caption or internal name contains this text",
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="List Sets in a Datasource",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_sets(params: ListSetsInput) -> str:
    """List the sets of a datasource, one line each.

    A line names the set by the caption modify_set and remove_set
    take, and says what it is: a manual set with its member count, a Top N set
    with its field and ranking, or a bin. With set_name, each matching set (by part of
    its caption or internal name, ignoring case and brackets) shows every member
    and the field of a manual set.
    A long reply ends after a complete set and says how many are shown.

    Args:
        params: Contains file_path, optional data_source_name and optional set_name.

    Returns:
        str: One line per set, or the details of the matching sets.
    """
    tree = _parse_workbook(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    sets = _sets(ds)
    if not sets:
        return f"No sets found in datasource '{ds_caption}'."

    infos = _read_sets(ds)
    if params.set_name:
        needle = params.set_name
        hits = [
            info
            for s, info in zip(sets, infos, strict=True)
            if _matches(needle, s.get("caption", ""), s.get("name", ""))
        ]
        if not hits:
            return f"No set in '{ds_caption}' matches '{needle}'."
        return _fit(
            [_set_details(info) for info in hits],
            head=f"{ds_caption}: {len(hits)} of {len(sets)} sets match '{needle}'",
            hint="set_name",
        )
    return _fit(
        [_set_line(info) for info in infos],
        head=f"{ds_caption}: {len(sets)} sets",
        hint="set_name",
    )


def _set_line(s: SetInfo) -> str:
    """Write the set's caption and what it is, in one line.

    Returns:
        ``<caption>: manual, N members``, ``<caption>: top N of <field> by <ranking>``,
        ``<caption>: bin of <field>, size <size>`` or ``<caption>: <function>``.
    """
    if s.members is not None:
        count = f"{len(s.members)} member{'' if len(s.members) == 1 else 's'}"
        ranges = ", also holds ranges" if s.mixed else ""
        return f"{s.caption}: manual, {count}{ranges}"
    if s.form in ("top", "bottom"):
        return f"{s.caption}: {s.form} {s.count} of {s.field} by {s.by_field}"
    if s.form == "bin":
        return f"{s.caption}: bin of {s.field}, size {s.size}"
    return f"{s.caption}: {s.form}"


def _set_details(s: SetInfo) -> str:
    """Write ``_set_line`` and, for a manual set, its field and every member.

    Returns:
        The lines of the set, joined by newlines.
    """
    lines = [_set_line(s)]
    if s.members is not None:
        if s.field:
            lines.append(f"field: {s.field}")
        lines += _wrap("members", s.members)
        if s.mixed:
            lines.append("change it with members")
    return "\n".join(lines)


def _set_captions(ds: etree._Element) -> str:
    """List the datasource's sets for a "set not found" error.

    Returns:
        The captions of the sets, or ``"none"``.
    """
    captions = [s.get("caption") or s.get("name", "").strip("[]") for s in _sets(ds)]
    return _names(captions) or "none"


class RemoveSetInput(ToolInput):
    """Input for removing a set from a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(..., description="Name of the set to remove", min_length=1)


@mcp.tool(
    annotations=ToolAnnotations(
        title="Remove a Set",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def remove_set(params: RemoveSetInput) -> str:
    """Remove a set from a datasource.

    A set still in use is not removed; the error says where it is used.

    Args:
        params: Contains file_path, data_source_name, and set_name.

    Returns:
        str: One line naming the removed set.

    Raises:
        ToolFailure: If the set is not found or still in use; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    group = _find_set(ds, params.set_name)
    if group is None:
        raise ToolFailure(
            f"Set '{params.set_name}' not found in datasource '{ds_caption}'. "
            f"Sets: {_set_captions(ds)}"
        )
    caption = group.get("caption") or group.get("name", "").strip("[]")
    note = _remove_unused(tree.getroot(), ds, group)
    _store_workbook(params.file_path, tree)
    return _reply(f"Removed set '{caption}'.", note)


class ModifySetInput(ToolInput):
    """Input for changing an existing set in place."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(..., description="Name of the set to change", min_length=1)
    add_members: list[str] | None = Field(
        default=None, description="Members to add to a manual set"
    )
    remove_members: list[str] | None = Field(
        default=None, description="Members to remove from a manual set"
    )
    members: list[str] | None = Field(
        default=None,
        description=(
            "Full new member list of a manual set; not with add_members or "
            "remove_members"
        ),
    )
    top_n: int | None = Field(
        default=None, ge=1, description="New number of members of a Top N set"
    )
    top_direction: str | None = Field(
        default=None, description="'top' or 'bottom' (Top N sets)"
    )
    top_by_field: str | None = Field(
        default=None, description="New field to rank by (Top N sets)"
    )


_MEMBER_INPUTS = ("add_members", "remove_members", "members")
_TOP_N_INPUTS = ("top_n", "top_direction", "top_by_field")


def _check_modify_inputs(params: ModifySetInput) -> None:
    """Check the change inputs against each other, before the workbook is read.

    Raises:
        ToolFailure: If no change is given, the direction is unknown or the inputs
            contradict each other; the message says why.
    """
    if not any(getattr(params, n) for n in (*_MEMBER_INPUTS, *_TOP_N_INPUTS)):
        raise ToolFailure(
            "No change given. Give add_members, remove_members or "
            "members for a manual set, or top_n, top_direction or "
            "top_by_field for a Top N set."
        )
    if params.top_direction and params.top_direction not in ("top", "bottom"):
        raise ToolFailure(
            f"top_direction must be 'top' or 'bottom', not '{params.top_direction}'."
        )
    if params.members and (params.add_members or params.remove_members):
        raise ToolFailure(
            "members can't be combined with add_members or remove_members."
        )
    remove = _values(params.remove_members)
    both = [v for v in _values(params.add_members) if v in remove]
    if both:
        quoted = [f"'{v}'" for v in both]
        raise ToolFailure(
            f"add_members and remove_members both name {_listed(quoted)}."
        )


def _change_top_n(
    ds: etree._Element, group: etree._Element, params: ModifySetInput, ds_caption: str
) -> tuple[bool, list[str]]:
    """Change the count, direction and ranking field of a "top" set.

    Only ``count`` and ``end`` of the end groupfilter and ``expression`` of the
    order groupfilter change; the tree changes only when every check passed.

    Returns:
        Whether the set changed, and the short facts of the reply: old → new per
        changed value, or why there is nothing to do.

    Raises:
        ToolFailure: If the set is not a Top N set or the ranking field is not
            found; the message says why.
    """
    end = group.find("groupfilter")
    order = end.find("groupfilter[@function='order']") if end is not None else None
    if end is None or order is None:
        raise ToolFailure("The set is not a Top N set.")
    changes: list[tuple[etree._Element, str, str, str]] = []
    if params.top_n:
        changes.append((end, "count", str(params.top_n), "count"))
    if params.top_direction:
        changes.append((end, "end", params.top_direction, "direction"))
    if params.top_by_field:
        col = _find_column_in_ds(ds, params.top_by_field, ignore_case=True)
        if col is None:
            raise ToolFailure(
                f"Field '{params.top_by_field}' not found in datasource '{ds_caption}'."
                f" {_FIELD_NAMES_HINT}"
            )
        changes.append((order, "expression", _ranking_expression(col), "ranked by"))

    facts = []
    for elem, attr, new, label in changes:
        old = elem.get(attr, "")
        if old != new:
            elem.set(attr, new)
            facts.append(f"{label} {old} → {new}")
    return (True, facts) if facts else (False, ["already has these values"])


@mcp.tool(
    annotations=ToolAnnotations(
        title="Modify a Set",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def modify_set(params: ModifySetInput) -> str:
    """Change an existing set in place.

    The internal name stays, so sheets and formulas that use the set keep working.
    Kind and field can't be changed, but a Top N set's number, direction and
    ranking field can. Members are compared exactly and aren't checked against the
    data.

    Args:
        params: Contains file_path, data_source_name, set_name and the change:
            add_members and/or remove_members, or members (manual sets);
            top_n, top_direction and/or top_by_field (Top N sets).

    Returns:
        str: One line with the changes: old → new values, added and removed
        members and the member count; ``No change: …`` when nothing is to change.

    Raises:
        ToolFailure: If the inputs don't fit each other or the set, or the set is
            not found; the message says why.
    """
    _check_modify_inputs(params)
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    group = _find_set(ds, params.set_name)
    if group is None:
        raise ToolFailure(
            f"Set '{params.set_name}' not found in '{ds_caption}'. "
            f"Sets: {_set_captions(ds)}"
        )
    set_name = group.get("caption") or group.get("name", "").strip("[]")

    form = _set_form(group)
    given_members = [n for n in _MEMBER_INPUTS if getattr(params, n)]
    given_top_n = [n for n in _TOP_N_INPUTS if getattr(params, n)]
    if form == "other":
        raise ToolFailure(
            f"Set '{set_name}' is neither a list of members nor a Top N set; "
            "its form can't be changed with this tool."
        )
    if form == "top" and given_members:
        raise ToolFailure(
            f"Set '{set_name}' is a Top N set. {_listed(given_members)} "
            "only apply to manual sets."
        )
    if form != "top" and given_top_n:
        raise ToolFailure(
            f"Set '{set_name}' is a manual set. {_listed(given_top_n)} "
            "only apply to Top N sets."
        )
    if form == "mixed" and not params.members:
        raise ToolFailure(
            f"Set '{set_name}' holds ranges as well as members; only "
            "members can change this set."
        )

    if form == "top":
        changed, facts = _change_top_n(ds, group, params, ds_caption)
    else:
        changed, facts = _change_members(
            ds,
            group,
            set_name,
            add_members=params.add_members,
            remove_members=params.remove_members,
            new_members=params.members,
        )
    if not changed:
        return _reply(f"No change: set '{set_name}' {'; '.join(facts)}.")
    _store_workbook(params.file_path, tree)
    return _reply(f"Modified set '{set_name}': {'; '.join(facts)}.")
