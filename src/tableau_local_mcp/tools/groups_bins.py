"""MCP tools that add custom groups and numeric bins to a datasource, and change groups."""

import math
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_lookup import _is_group
from tableau_local_mcp.formula_fields import _check_new_field_name
from tableau_local_mcp.formula_text import _escape_name
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.set_xml import _member_value
from tableau_local_mcp.value_places import _follow_labels, _formulas_naming
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _find_column_in_ds, _find_datasource
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _caption(col: etree._Element) -> str:
    """Return a column's caption, or its internal name without brackets.

    Returns:
        The name to show for the column.
    """
    return col.get("caption") or col.get("name", "").strip("[]")


class AddGroupInput(ToolInput):
    """Input for adding a custom group to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    group_name: str = Field(
        ...,
        description="Display name for the group (e.g., 'Region Groups')",
        min_length=1,
        max_length=200,
    )
    field_name: str = Field(
        ..., description="The dimension field to group (e.g., 'State/Province')"
    )
    groups: dict[Any, Any] = Field(
        ...,
        description="Mapping of group label to list of members. Example: {'Northeast': ['New York', 'Massachusetts'], 'West Coast': ['California', 'Oregon']}",
    )


@mcp.tool(
    annotations=tool_labels(
        read_only=False, destructive=False, idempotent=True, title="Add a Custom Group"
    ),
)
async def add_group(params: AddGroupInput) -> str:
    """Add a custom group to a datasource (combines dimension values into named groups).

    Example: Group states into 'Northeast', 'West Coast', etc.

    Args:
        params: Contains file_path, data_source_name, group_name, field_name,
            and groups dict mapping group labels to member lists.

    Returns:
        str: One line naming the new group.

    Raises:
        ToolFailure: If the members, the field or the name don't fit; the message
            says why.
    """
    for group_label, members in params.groups.items():
        if not isinstance(members, list) or not all(
            isinstance(member, str) for member in members
        ):
            raise ToolFailure(
                f"Members of group '{group_label}' must be a list of text, "
                f"e.g. ['East', 'West']."
            )

    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    src_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
    if src_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        )

    caption = _check_new_field_name(ds, params.group_name, ds_caption)

    # A group is a <column> whose categorical-bin calculation maps each
    # member of the source field to its group label; no <group> element.
    col_elem = _insert_in_ds_order(ds, "column")
    col_elem.set("caption", caption)
    col_elem.set("datatype", "string")
    col_elem.set("name", _escape_name(caption))
    col_elem.set("role", "dimension")
    col_elem.set("type", "nominal")

    calc_elem = etree.SubElement(col_elem, "calculation")
    calc_elem.set("class", "categorical-bin")
    calc_elem.set("column", src_col.get("name", ""))
    calc_elem.set("new-bin", "true")

    for group_label, members in params.groups.items():
        bin_elem = etree.SubElement(calc_elem, "bin", value=f'"{group_label}"')
        for member_val in members:
            etree.SubElement(bin_elem, "value").text = f'"{member_val}"'

    _store_workbook(params.file_path, tree)
    return _reply(f"Added group '{caption}'.")


class AddBinInput(ToolInput):
    """Input for adding a bin field to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The numeric measure field to bin (e.g., 'Sales')"
    )
    bin_size: float = Field(
        ..., description="Size of each bin (e.g., 1000 for $0-$1K, $1K-$2K, etc.)", gt=0
    )
    bin_name: str | None = Field(
        default=None, description="Custom display name (defaults to 'FieldName (bin)')"
    )


@mcp.tool(
    annotations=tool_labels(
        read_only=False, destructive=False, idempotent=True, title="Add a Bin Field"
    ),
)
async def add_bin(params: AddBinInput) -> str:
    """Add a bin field to a datasource (groups numeric values into ranges).

    Example: Sales binned at 1000 creates ranges $0-$1K, $1K-$2K, etc.

    Args:
        params: Contains file_path, data_source_name, field_name, bin_size,
            and optional bin_name.

    Returns:
        str: One line naming the new bin; its name may be generated.

    Raises:
        ToolFailure: If the bin size, the field or the name don't fit; the message
            says why.
    """
    if not math.isfinite(params.bin_size):
        raise ToolFailure(f"bin_size must be a finite number, not {params.bin_size}.")

    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    src_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
    if src_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        )
    field_caption = _caption(src_col)

    display_name = _check_new_field_name(
        ds, params.bin_name or f"{field_caption} (bin)", ds_caption
    )

    # Bins in Tableau are <column> elements with a <calculation class="bin"> child.
    # Real Tableau XML structure:
    #   <column aggregation='None' caption='Sales (bin)' datatype='integer'
    #          name='[Sales (bin)]' role='dimension' type='ordinal'>
    #     <calculation class='bin' decimals='0' formula='[Sales]' peg='0' size='500' />
    #   </column>
    col_elem = _insert_in_ds_order(ds, "column")
    col_elem.set("aggregation", "None")
    col_elem.set("caption", display_name)
    col_elem.set("datatype", "integer")
    col_elem.set("name", _escape_name(display_name))
    col_elem.set("role", "dimension")
    col_elem.set("type", "ordinal")

    calc_elem = etree.SubElement(col_elem, "calculation")
    calc_elem.set("class", "bin")
    calc_elem.set("decimals", "0")
    calc_elem.set("formula", src_col.get("name", ""))
    calc_elem.set("peg", "0")
    calc_elem.set(
        "size",
        str(int(params.bin_size))
        if params.bin_size == int(params.bin_size)
        else str(params.bin_size),
    )

    _store_workbook(params.file_path, tree)
    return _reply(f"Added bin '{display_name}'.")


class ModifyGroupInput(ToolInput):
    """Input for renaming and removing the labels of a group."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(..., description="The group field (e.g., 'Region Groups')")
    rename_groups: dict[str, str] | None = Field(
        default=None, description="Group labels to rename, {old: new}"
    )
    remove_groups: list[str] | None = Field(
        default=None,
        description="Group labels to remove; their members show their own value",
    )


def _check_labels(
    known: list[str], rename: dict[str, str], remove: list[str], group: str
) -> None:
    """Check the label changes of a group before anything is changed.

    Raises:
        ToolFailure: If nothing is given, a label is unknown or both renamed and
            removed, or a new name is blank, taken or given twice.
    """
    if not rename and not remove:
        raise ToolFailure("Give rename_groups or remove_groups.")
    unknown = [label for label in (*rename, *remove) if label not in known]
    if unknown:
        labels = ", ".join(f"'{label}'" for label in unknown)
        raise ToolFailure(
            f"No group {labels} in '{group}'. Groups: {', '.join(known) or 'none'}"
        )
    for label in remove:
        if label in rename:
            raise ToolFailure(f"'{label}' can't be both renamed and removed.")
    new_names = list(rename.values())
    for new in new_names:
        if not new:
            raise ToolFailure("A group label can't be blank.")
        if new in known:
            raise ToolFailure(f"A group '{new}' already exists in '{group}'.")
        if new_names.count(new) > 1:
            raise ToolFailure(f"Two groups can't both be renamed to '{new}'.")


def _change_labels(calc: etree._Element, labels: dict[str, str | None]) -> None:
    """Rename or remove the bins and the "Other" label of a group's calculation."""
    for group in calc.findall("bin"):
        label = _member_value(group.get("value", ""))
        if label not in labels:
            continue
        new = labels[label]
        if new is None:
            calc.remove(group)
        else:
            group.set("value", f'"{new}"')
            group.set("default-name", "false")
    default = calc.get("default")
    if default is not None and (label := _member_value(default)) in labels:
        new = labels[label]
        if new is None:
            del calc.attrib["default"]
        else:
            calc.set("default", f'"{new}"')


@mcp.tool(
    annotations=tool_labels(
        read_only=False, destructive=True, idempotent=True, title="Change a Group"
    ),
)
async def modify_group(params: ModifyGroupInput) -> str:
    """Rename or remove the group labels of a group field.

    Filters, sets, colours, sorts, aliases and other groups that name a label follow
    a rename and are cleaned up after a removal. Formulas are not rewritten.

    Args:
        params: Contains file_path, data_source_name, field_name, rename_groups
            and remove_groups.

    Returns:
        str: The group, where a removed label was cleaned up and the calculated
        fields that still name a changed label.

    Raises:
        ToolFailure: If the field is no group, a label change doesn't fit, or a
            filter would show nothing, a set would be empty or a range ends at a
            changed label; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
    if col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        )
    calc = col.find("calculation")
    if calc is None or not _is_group(col):
        raise ToolFailure(f"'{params.field_name}' is not a group.")
    caption = _caption(col)

    rename = {
        _member_value(old): new for old, new in (params.rename_groups or {}).items()
    }
    remove = [_member_value(label) for label in params.remove_groups or []]
    stored = [group.get("value", "") for group in calc.findall("bin")]
    if (default := calc.get("default")) is not None:
        stored.append(default)
    known = list(dict.fromkeys(_member_value(value) for value in stored))
    _check_labels(known, rename, remove, caption)

    labels: dict[str, str | None] = {**rename, **dict.fromkeys(remove)}
    _change_labels(calc, labels)
    root = tree.getroot()
    cleaned = _follow_labels(root, ds, col, labels)
    formulas = _formulas_naming(root, ds, col, list(labels))

    _store_workbook(params.file_path, tree)
    removed = ", ".join(f"'{label}'" for label in dict.fromkeys(remove))
    changed = ", ".join(f"'{label}'" for label in labels)
    return _reply(
        f"Changed group '{caption}'.",
        f"Cleaned up {removed} in: {', '.join(cleaned)}." if cleaned else "",
        f"Formulas that still name {changed}: {', '.join(formulas)}."
        if formulas
        else "",
    )
