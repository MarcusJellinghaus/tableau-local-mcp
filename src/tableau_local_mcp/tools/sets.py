"""MCP tools that add, list, change and remove datasource sets."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


def _check_unused_inputs(params: AddSetInput) -> str | None:
    """Reject members together with any Top N input.

    top_direction counts as given only as "bottom": "top" is the default.
    An empty list or text counts as not given.

    Returns:
        An ``Error …`` reply naming every given input, or None.
    """
    top_n_inputs = {
        "top_n": params.top_n,
        "top_by_field": params.top_by_field,
        "top_direction": params.top_direction == "bottom",
    }
    names = [name for name, value in top_n_inputs.items() if value]
    if params.members and names:
        return f"Error: {_listed(['members', *names])} can't be combined; give only one kind."
    return None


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
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, set_name, field_name,
            and either members (manual) or top_n/top_by_field (Top N).

    Returns:
        str: Confirmation with set details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        error = _check_unused_inputs(params)
        if error:
            return error
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        existing_sets = _sets(ds)
        for grp in ds.findall("group"):
            if grp.get("caption", "").lower() == params.set_name.lower():
                if grp in existing_sets:
                    return (
                        f"Error: A set named '{params.set_name}' already exists in "
                        f"'{ds_caption}'. To change it, use tableau_modify_set."
                    )
                return f"Error: A set named '{params.set_name}' already exists in '{ds_caption}'."

        if params.top_direction not in ("top", "bottom") and not (
            params.members and not params.top_direction
        ):
            return (
                f"Error: top_direction must be 'top' or 'bottom', "
                f"not '{params.top_direction}'."
            )

        field_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
        if field_col is None:
            return (
                f"Error: Field '{params.field_name}' not found in datasource "
                f"'{ds_caption}'."
            )
        level = field_col.get("name", "")

        by_col = None
        if params.top_n and params.top_by_field:
            by_col = _find_column_in_ds(ds, params.top_by_field, ignore_case=True)
            if by_col is None:
                return (
                    f"Error: Field '{params.top_by_field}' not found in datasource "
                    f"'{ds_caption}'."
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

            set_type = "manual"
            detail = f"Members: {', '.join(members)}"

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
            etree.SubElement(
                gf_order, "groupfilter", function="level-members", level=level
            )

            set_type = (
                f"Top {params.top_n}"
                if params.top_direction == "top"
                else f"Bottom {params.top_n}"
            )
            detail = f"By: {params.top_by_field}"

        else:
            return "Error: Provide either 'members' (for manual set) or 'top_n' + 'top_by_field' (for Top N set)."

        _store_workbook(params.filepath, tree)
        return (
            f"Successfully added set to datasource '{ds_caption}':\n\n"
            f"- **Name:** {params.set_name}\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Type:** {set_type}\n"
            f"- **{detail}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding set: {type(e).__name__}: {e}"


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
    """List all sets defined in a datasource.

    Args:
        params: Contains filepath and optional datasource_name.

    Returns:
        str: Markdown list of sets with their type and configuration.
    """
    try:
        tree = _parse_workbook(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        sets = _sets(ds)
        if not sets:
            return f"No sets found in datasource '{ds_caption}'."

        lines = [f"# Sets in '{ds_caption}'\n"]
        for s in sets:
            name = s.get("caption", s.get("name", "?"))
            lines.append(f"### {name}")

            gf = s.find("groupfilter")
            form = _set_form(s)
            if form in ("members", "single", "mixed"):
                values = [_member_value(m.get("member", "")) for m in _member_elems(s)]
                lines.append("- **Type:** Manual set")
                lines.append(f"- **Members ({len(values)}):** {_names(values)}")
                if form == "mixed":
                    lines.append("- **Also holds ranges:** change it with new_members")
            elif gf is not None:
                func = gf.get("function", "")
                if func == "end":
                    count = gf.get("count", "?")
                    direction = gf.get("end", "top")
                    # Older workbooks of this tool kept field and ranking as attributes.
                    levels = gf.find(".//groupfilter[@function='level-members']")
                    order = gf.find(".//groupfilter[@function='order']")
                    field = (
                        levels.get("level", "?")
                        if levels is not None
                        else gf.get("field", "?")
                    )
                    by_field = (
                        order.get("expression", "?")
                        if order is not None
                        else gf.get(_USER + "ui-filter-by-field", "?")
                    )
                    lines.append(
                        f"- **Type:** {'Top' if direction == 'top' else 'Bottom'} {count}"
                    )
                    lines.append(f"- **Field:** {field}")
                    lines.append(f"- **Ranked by:** {by_field}")
                elif func == "bucket":
                    field = gf.get("expression", "?")
                    size_gf = gf.find("groupfilter")
                    size = (
                        size_gf.get("expression", "?") if size_gf is not None else "?"
                    )
                    lines.append("- **Type:** Bin")
                    lines.append(f"- **Field:** {field}")
                    lines.append(f"- **Bin Size:** {size}")
                else:
                    lines.append(f"- **Type:** {func}")
            lines.append("")

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing sets: {type(e).__name__}: {e}"


class RemoveSetInput(BaseModel):
    """Input for removing a set from a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    set_name: str = Field(..., description="Name of the set to remove", min_length=1)

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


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

    Args:
        params: Contains filepath, datasource_name, and set_name.

    Returns:
        str: Confirmation or error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        for grp in ds.findall("group"):
            caption = grp.get("caption", grp.get("name", ""))
            if caption.lower() == params.set_name.lower():
                ds.remove(grp)
                _store_workbook(params.filepath, tree)
                return (
                    f"Successfully removed set '{caption}' from '{ds_caption}'.\n\n"
                    f"**Important:** Call `tableau_save_workbook` to persist."
                )

        return f"Set '{params.set_name}' not found in datasource '{ds_caption}'."

    except Exception as e:
        return f"Error removing set: {type(e).__name__}: {e}"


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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


_MEMBER_INPUTS = ("add_members", "remove_members", "new_members")
_TOP_N_INPUTS = ("new_top_n", "new_top_direction", "new_top_by_field")


def _check_modify_inputs(params: ModifySetInput) -> str | None:
    """Check the change inputs against each other, before the workbook is read.

    Returns:
        An ``Error: …`` text, or None.
    """
    if not any(getattr(params, n) for n in (*_MEMBER_INPUTS, *_TOP_N_INPUTS)):
        return (
            "Error: No change given. Give add_members, remove_members or "
            "new_members for a manual set, or new_top_n, new_top_direction or "
            "new_top_by_field for a Top N set."
        )
    if params.new_top_direction and params.new_top_direction not in ("top", "bottom"):
        return (
            "Error: new_top_direction must be 'top' or 'bottom', "
            f"not '{params.new_top_direction}'."
        )
    if params.new_members and (params.add_members or params.remove_members):
        return (
            "Error: new_members can't be combined with add_members or remove_members."
        )
    remove = _values(params.remove_members)
    both = [v for v in _values(params.add_members) if v in remove]
    if both:
        quoted = [f"'{v}'" for v in both]
        return f"Error: add_members and remove_members both name {_listed(quoted)}."
    return None


def _change_top_n(
    ds: etree._Element, group: etree._Element, params: ModifySetInput, ds_caption: str
) -> list[str] | str:
    """Change the count, direction and ranking field of a "top" set.

    Only ``count`` and ``end`` of the end groupfilter and ``expression`` of the
    order groupfilter change; the tree changes only when every check passed.

    Returns:
        The reply lines, ``["nothing changed"]`` when every value is the current
        one, or an ``Error: …`` text.
    """
    end = group.find("groupfilter")
    order = end.find("groupfilter[@function='order']") if end is not None else None
    if end is None or order is None:
        return "Error: The set is not a Top N set."
    changes: list[tuple[etree._Element, str, str, str]] = []
    if params.new_top_n:
        changes.append((end, "count", str(params.new_top_n), "Count"))
    if params.new_top_direction:
        changes.append((end, "end", params.new_top_direction, "Direction"))
    if params.new_top_by_field:
        col = _find_column_in_ds(ds, params.new_top_by_field, ignore_case=True)
        if col is None:
            return (
                f"Error: Field '{params.new_top_by_field}' not found in datasource "
                f"'{ds_caption}'."
            )
        changes.append((order, "expression", _ranking_expression(col), "Ranked by"))

    lines = []
    for elem, attr, new, label in changes:
        old = elem.get(attr, "")
        if old != new:
            elem.set(attr, new)
            lines.append(f"- {label}: {old} → {new}")
    return lines or ["nothing changed"]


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
    data. Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, set_name and the change:
            add_members and/or remove_members, or new_members (manual sets);
            new_top_n, new_top_direction and/or new_top_by_field (Top N sets).

    Returns:
        str: The changes made, or an error message.
    """
    try:
        error = _check_modify_inputs(params)
        if error:
            return error
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)
        group = _find_set(ds, params.set_name)
        if group is None:
            sets = [
                s.get("caption") or s.get("name", "").strip("[]") for s in _sets(ds)
            ]
            return (
                f"Error: Set '{params.set_name}' not found in '{ds_caption}'. "
                f"Sets: {_names(sets) or 'none'}"
            )
        set_name = group.get("caption") or group.get("name", "").strip("[]")

        form = _set_form(group)
        given_members = [n for n in _MEMBER_INPUTS if getattr(params, n)]
        given_top_n = [n for n in _TOP_N_INPUTS if getattr(params, n)]
        if form == "other":
            return (
                f"Error: Set '{set_name}' is neither a list of members nor a Top N set; "
                "its form can't be changed with this tool."
            )
        if form == "top" and given_members:
            return (
                f"Error: Set '{set_name}' is a Top N set. {_listed(given_members)} "
                "only apply to manual sets."
            )
        if form != "top" and given_top_n:
            return (
                f"Error: Set '{set_name}' is a manual set. {_listed(given_top_n)} "
                "only apply to Top N sets."
            )
        if form == "mixed" and not params.new_members:
            return (
                f"Error: Set '{set_name}' holds ranges as well as members; only "
                "new_members can change this set."
            )

        if form == "top":
            lines = _change_top_n(ds, group, params, ds_caption)
        else:
            lines = _change_members(
                ds,
                group,
                set_name,
                add_members=params.add_members,
                remove_members=params.remove_members,
                new_members=params.new_members,
            )
        if isinstance(lines, str):
            return lines
        if lines[0] == "nothing changed":
            return "\n".join(
                [f"Set '{set_name}' in '{ds_caption}': nothing changed.", *lines[1:]]
            )
        _store_workbook(params.filepath, tree)
        return "\n".join(
            [
                f"Changed set '{set_name}' in '{ds_caption}':",
                *lines,
                "",
                "**Important:** Call `tableau_save_workbook` to persist.",
            ]
        )

    except Exception as e:
        return f"Error modifying set: {type(e).__name__}: {e}"
