"""MCP tools that add, list, change and remove datasource sets."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit, _matches, _wrap
from tableau_local_mcp.set_xml import (
    _USER,
    _change_members,
    _find_set,
    _listed,
    _member_elems,
    _member_value,
    _names,
    _ranking_expression,
    _set_form,
    _sets,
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


class AddSetInput(BaseModel):
    """Input for adding a set to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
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
    name="tableau_add_set",
    annotations=ToolAnnotations(
        title="Add a Set",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_set(params: AddSetInput) -> str:
    """Add a set to a datasource in a Tableau workbook.

    Supports manual sets (explicit member list) and Top N sets (top/bottom N
    by a measure). field_name and top_by_field are matched by caption or name,
    ignoring case; a calculated measure ranks as it is, any other measure by its SUM.
    members together with Top N inputs are an error.

    Args:
        params: Contains filepath, datasource_name, set_name, field_name,
            and either members (manual) or top_n/top_by_field (Top N).

    Returns:
        str: One line naming the new set.

    Raises:
        ToolFailure: If the inputs don't fit, a field is not found or the name is
            used; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    _check_unused_inputs(params)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    existing_sets = _sets(ds)
    for grp in ds.findall("group"):
        if grp.get("caption", "").lower() == params.set_name.lower():
            if grp in existing_sets:
                raise ToolFailure(
                    f"A set named '{params.set_name}' already exists in "
                    f"'{ds_caption}'. To change it, use tableau_modify_set."
                )
            raise ToolFailure(
                f"A set named '{params.set_name}' already exists in '{ds_caption}'."
            )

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
        )
    level = field_col.get("name", "")

    by_col = None
    if params.top_n and params.top_by_field:
        by_col = _find_column_in_ds(ds, params.top_by_field, ignore_case=True)
        if by_col is None:
            raise ToolFailure(
                f"Field '{params.top_by_field}' not found in datasource '{ds_caption}'."
            )

    internal_name = f"[{params.set_name}]"

    group_elem = _insert_in_ds_order(ds, "group")
    group_elem.set("caption", params.set_name)
    group_elem.set("name", internal_name)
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

    _store_workbook(params.filepath, tree)
    return _reply(f"Added set '{params.set_name}'.")


@mcp.tool(
    name="tableau_list_sets",
    annotations=ToolAnnotations(
        title="List Sets in a Datasource",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_sets(params: DatasourceSelector) -> str:
    """List the sets of a datasource, one line each.

    A line names the set by the caption tableau_modify_set and tableau_remove_set
    take, and says what it is: a manual set with its member count, a Top N set
    with its field and ranking, or a bin. With name, each matching set (by part of
    its caption or internal name, ignoring case and brackets) shows every member.
    A long reply ends after a complete set and says how many are shown.

    Args:
        params: Contains filepath, optional datasource_name and optional name.

    Returns:
        str: One line per set, or the details of the matching sets.
    """
    tree = _parse_workbook(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    sets = _sets(ds)
    if not sets:
        return f"No sets found in datasource '{ds_caption}'."

    if params.name:
        needle = params.name
        hits = [
            s for s in sets if _matches(needle, s.get("caption", ""), s.get("name", ""))
        ]
        if not hits:
            return f"No set in '{ds_caption}' matches '{needle}'."
        return _fit(
            [_set_details(s) for s in hits],
            head=f"{ds_caption}: {len(hits)} of {len(sets)} sets match '{needle}'",
            hint="name",
        )
    return _fit(
        [_set_line(s) for s in sets],
        head=f"{ds_caption}: {len(sets)} sets",
        hint="name",
    )


def _manual_values(s: etree._Element) -> list[str] | None:
    """Read the members of a manual set.

    Returns:
        The member values, or None when the set is not a manual set.
    """
    if _set_form(s) not in ("members", "single", "mixed"):
        return None
    return [_member_value(m.get("member", "")) for m in _member_elems(s)]


def _set_line(s: etree._Element) -> str:
    """Write the set's caption and what it is, in one line.

    Returns:
        ``<caption>: manual, N members``, ``<caption>: top N of <field> by <ranking>``,
        ``<caption>: bin of <field>, size <size>`` or ``<caption>: <function>``.
    """
    caption = s.get("caption") or s.get("name", "?")
    values = _manual_values(s)
    if values is not None:
        count = f"{len(values)} member{'' if len(values) == 1 else 's'}"
        ranges = ", also holds ranges" if _set_form(s) == "mixed" else ""
        return f"{caption}: manual, {count}{ranges}"
    gf = s.find("groupfilter")
    func = gf.get("function", "") if gf is not None else ""
    if gf is not None and func == "end":
        direction = "top" if gf.get("end", "top") == "top" else "bottom"
        # Older workbooks of this tool kept field and ranking as attributes.
        levels = gf.find(".//groupfilter[@function='level-members']")
        order = gf.find(".//groupfilter[@function='order']")
        field = levels.get("level", "?") if levels is not None else gf.get("field", "?")
        by_field = (
            order.get("expression", "?")
            if order is not None
            else gf.get(_USER + "ui-filter-by-field", "?")
        )
        return f"{caption}: {direction} {gf.get('count', '?')} of {field} by {by_field}"
    if gf is not None and func == "bucket":
        size_gf = gf.find("groupfilter")
        size = size_gf.get("expression", "?") if size_gf is not None else "?"
        return f"{caption}: bin of {gf.get('expression', '?')}, size {size}"
    return f"{caption}: {func or 'no definition'}"


def _set_details(s: etree._Element) -> str:
    """Write ``_set_line`` and, for a manual set, every member.

    Returns:
        The lines of the set, joined by newlines.
    """
    lines = [_set_line(s)]
    values = _manual_values(s)
    if values is not None:
        lines += _wrap("members", values)
        if _set_form(s) == "mixed":
            lines.append("change it with new_members")
    return "\n".join(lines)


class RemoveSetInput(BaseModel):
    """Input for removing a set from a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(..., description="Name of the set to remove", min_length=1)


@mcp.tool(
    name="tableau_remove_set",
    annotations=ToolAnnotations(
        title="Remove a Set",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_remove_set(params: RemoveSetInput) -> str:
    """Remove a set from a datasource.

    A set still in use is not removed; the error says where it is used.

    Args:
        params: Contains filepath, datasource_name, and set_name.

    Returns:
        str: One line naming the removed set.

    Raises:
        ToolFailure: If the set is not found or still in use; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    group = _find_set(ds, params.set_name)
    if group is None:
        raise ToolFailure(
            f"Set '{params.set_name}' not found in datasource '{ds_caption}'."
        )
    caption = group.get("caption") or group.get("name", "").strip("[]")
    note = _remove_unused(tree.getroot(), ds, group)
    _store_workbook(params.filepath, tree)
    return _reply(f"Removed set '{caption}'.", note)


class ModifySetInput(BaseModel):
    """Input for changing an existing set in place."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(..., description="Name of the set to change", min_length=1)
    add_members: list[str] | None = Field(
        default=None, description="Members to add to a manual set"
    )
    remove_members: list[str] | None = Field(
        default=None, description="Members to remove from a manual set"
    )
    new_members: list[str] | None = Field(
        default=None,
        description=(
            "Full new member list of a manual set; not with add_members or "
            "remove_members"
        ),
    )
    new_top_n: int | None = Field(
        default=None, ge=1, description="New number of members of a Top N set"
    )
    new_top_direction: str | None = Field(
        default=None, description="'top' or 'bottom' (Top N sets)"
    )
    new_top_by_field: str | None = Field(
        default=None, description="New field to rank by (Top N sets)"
    )


_MEMBER_INPUTS = ("add_members", "remove_members", "new_members")
_TOP_N_INPUTS = ("new_top_n", "new_top_direction", "new_top_by_field")


def _check_modify_inputs(params: ModifySetInput) -> None:
    """Check the change inputs against each other, before the workbook is read.

    Raises:
        ToolFailure: If no change is given, the direction is unknown or the inputs
            contradict each other; the message says why.
    """
    if not any(getattr(params, n) for n in (*_MEMBER_INPUTS, *_TOP_N_INPUTS)):
        raise ToolFailure(
            "No change given. Give add_members, remove_members or "
            "new_members for a manual set, or new_top_n, new_top_direction or "
            "new_top_by_field for a Top N set."
        )
    if params.new_top_direction and params.new_top_direction not in ("top", "bottom"):
        raise ToolFailure(
            "new_top_direction must be 'top' or 'bottom', "
            f"not '{params.new_top_direction}'."
        )
    if params.new_members and (params.add_members or params.remove_members):
        raise ToolFailure(
            "new_members can't be combined with add_members or remove_members."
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
    if params.new_top_n:
        changes.append((end, "count", str(params.new_top_n), "count"))
    if params.new_top_direction:
        changes.append((end, "end", params.new_top_direction, "direction"))
    if params.new_top_by_field:
        col = _find_column_in_ds(ds, params.new_top_by_field, ignore_case=True)
        if col is None:
            raise ToolFailure(
                f"Field '{params.new_top_by_field}' not found in datasource "
                f"'{ds_caption}'."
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
    name="tableau_modify_set",
    annotations=ToolAnnotations(
        title="Modify a Set",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_modify_set(params: ModifySetInput) -> str:
    """Change an existing set in place.

    The internal name stays, so sheets and formulas that use the set keep working.
    Kind and field can't be changed, but a Top N set's number, direction and
    ranking field can. Members are compared exactly and aren't checked against the
    data.

    Args:
        params: Contains filepath, datasource_name, set_name and the change:
            add_members and/or remove_members, or new_members (manual sets);
            new_top_n, new_top_direction and/or new_top_by_field (Top N sets).

    Returns:
        str: One line with the changes: old → new values, added and removed
        members and the member count; ``No change: …`` when nothing is to change.

    Raises:
        ToolFailure: If the inputs don't fit each other or the set, or the set is
            not found; the message says why.
    """
    _check_modify_inputs(params)
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    group = _find_set(ds, params.set_name)
    if group is None:
        sets = [s.get("caption") or s.get("name", "").strip("[]") for s in _sets(ds)]
        raise ToolFailure(
            f"Set '{params.set_name}' not found in '{ds_caption}'. "
            f"Sets: {_names(sets) or 'none'}"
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
    if form == "mixed" and not params.new_members:
        raise ToolFailure(
            f"Set '{set_name}' holds ranges as well as members; only "
            "new_members can change this set."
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
            new_members=params.new_members,
        )
    if not changed:
        return _reply(f"No change: set '{set_name}' {'; '.join(facts)}.")
    _store_workbook(params.filepath, tree)
    return _reply(f"Modified set '{set_name}': {'; '.join(facts)}.")
