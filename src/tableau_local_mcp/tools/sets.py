"""MCP tools that add, list and remove datasource sets."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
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
        names = ["members", *names]
        listed = f"{', '.join(names[:-1])} and {names[-1]}"
        return f"Error: {listed} can't be combined; give only one kind."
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

        for grp in ds.findall("group"):
            if grp.get("caption", "").lower() == params.set_name.lower():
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
        group_elem.set(
            "{http://www.tableausoftware.com/xml/user}ui-builder", "filter-group"
        )

        if params.members:
            gf_union = etree.SubElement(group_elem, "groupfilter")
            gf_union.set("function", "union")
            gf_union.set(
                "{http://www.tableausoftware.com/xml/user}ui-marker", "filter-group"
            )

            for member_val in params.members:
                gf_member = etree.SubElement(gf_union, "groupfilter")
                gf_member.set("function", "member")
                gf_member.set("level", level)
                gf_member.set("member", f'"{member_val}"')

            set_type = "manual"
            detail = f"Members: {', '.join(params.members)}"

        elif params.top_n and by_col is not None:
            # A calculated measure is already aggregated, so it ranks alone.
            by_name = by_col.get("name", "")
            if by_col.find("calculation") is not None:
                expression = by_name
            else:
                expression = f"SUM({by_name})"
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

        sets = []
        for grp in ds.findall("group"):
            ui_builder = grp.get(
                "{http://www.tableausoftware.com/xml/user}ui-builder", ""
            )
            if ui_builder == "filter-group":
                sets.append(grp)

        if not sets:
            return f"No sets found in datasource '{ds_caption}'."

        lines = [f"# Sets in '{ds_caption}'\n"]
        for s in sets:
            name = s.get("caption", s.get("name", "?"))
            lines.append(f"### {name}")

            gf = s.find("groupfilter")
            if gf is not None:
                func = gf.get("function", "")
                if func == "union":
                    members = gf.findall("groupfilter")
                    member_vals = [
                        m.get("member", "?").replace('"', "") for m in members
                    ]
                    lines.append("- **Type:** Manual set")
                    lines.append(
                        f"- **Members ({len(member_vals)}):** {', '.join(member_vals[:10])}"
                    )
                    if len(member_vals) > 10:
                        lines.append(f"  _(and {len(member_vals) - 10} more)_")
                elif func == "end":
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
                        else gf.get(
                            "{http://www.tableausoftware.com/xml/user}ui-filter-by-field",
                            "?",
                        )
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
