"""MCP tools that add value aliases, field folders and table calculations."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.formula_fields import _prepare_new_field
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.value_keys import _bare_key, _value_key
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _check_formula,
    _find_column_in_ds,
    _find_datasource,
)
from tableau_local_mcp.xml_order import _insert_after_last, _insert_in_ds_order

# Children of a <column> that come before its <aliases>
_ALIASES_PRECEDING = ("server-captions", "calculation", "utility-members")


class AddAliasInput(BaseModel):
    """Input for adding aliases (renaming field values) to a field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The dimension field to add aliases to (e.g., 'Ship Mode')"
    )
    aliases: dict[Any, Any] = Field(
        ...,
        description="Mapping of original value to alias. Example: {'Standard Class': 'Standard', 'First Class': 'Express'}",
    )


@mcp.tool(
    name="tableau_add_alias",
    annotations=ToolAnnotations(
        title="Add Aliases to a Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_add_alias(params: AddAliasInput) -> str:
    """Add, change or remove aliases (display names for values) of a field.

    Existing aliases are kept; only the values given change. Giving a value
    itself as its alias (North → North) removes that alias. Values are
    matched exactly, so North → north sets an alias.

    Example: Rename 'Standard Class' to 'Standard', 'First Class' to 'Express'.

    Args:
        params: Contains filepath, datasource_name, field_name, and aliases dict.

    Returns:
        str: One line naming the field, plus the values given to remove that had
        no alias.

    Raises:
        ToolFailure: If the field is not found or the aliases are missing or not
            text; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    target_col = _editable_column(ds, params.field_name, ignore_case=True)
    if target_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        )

    if not params.aliases:
        raise ToolFailure("No aliases given.")
    not_text = [str(k) for k, v in params.aliases.items() if not isinstance(v, str)]
    if not_text:
        raise ToolFailure(f"Alias values must be text: {', '.join(not_text)}")

    dtype = target_col.get("datatype", "string")
    # An lxml element without children is falsy, so compare with None
    aliases_elem = target_col.find("aliases")
    if aliases_elem is None:
        # The schema allows no 'enabled' attribute on a column's <aliases>
        aliases_elem = _insert_after_last(
            target_col, etree.Element("aliases"), _ALIASES_PRECEDING
        )

    absent: list[str] = []
    for original, alias in ((str(k), v) for k, v in params.aliases.items()):
        # Remove every entry of the value; the new one takes the first's place
        matches = [
            a
            for a in aliases_elem.findall("alias")
            if _bare_key(a.get("key", "")) == original
        ]
        pos = aliases_elem.index(matches[0]) if matches else len(aliases_elem)
        for match in matches:
            aliases_elem.remove(match)
        if alias == original:
            if not matches:
                absent.append(f"'{original}'")
            continue
        alias_elem = etree.Element("alias")
        # Tableau writes key before value
        alias_elem.set("key", _value_key(original, dtype))
        alias_elem.set("value", alias)
        aliases_elem.insert(pos, alias_elem)

    if not aliases_elem.findall("alias"):
        target_col.remove(aliases_elem)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Updated aliases of '{params.field_name}'.",
        f"No alias to remove: {', '.join(absent)}." if absent else "",
    )


class OrganizeFoldersInput(BaseModel):
    """Input for creating/managing field folders in a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    folder_name: str = Field(
        ..., description="Name of the folder to create or update", min_length=1
    )
    role: str = Field(
        default="dimensions",
        description="No effect: folders hold dimensions and measures.",
    )
    field_names: list[str] = Field(
        ..., description="List of field names to include in this folder"
    )

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        """Check that the role is 'dimensions' or 'measures'.

        Returns:
            The unchanged role.

        Raises:
            ValueError: If the role is anything else.
        """
        if v not in ("dimensions", "measures"):
            raise ValueError("role must be 'dimensions' or 'measures'")
        return v


def _show_folders(ds: etree._Element) -> bool:
    """Make the field list show folders, not tables; True when it showed tables before.

    Sets ``show-structure='false'`` on the datasource's ``<layout>``, creating
    it when missing: with ``show-structure='true'`` Tableau groups the field
    list by table and folders don't show. Any value other than ``'false'``
    counts as showing tables.

    Returns:
        True when the field list was grouped by table before the call.
    """
    layout = ds.find("layout")
    if layout is None:
        layout = _insert_in_ds_order(ds, "layout")
        layout.set("dim-ordering", "alphabetic")
        layout.set("measure-ordering", "alphabetic")
    changed = layout.get("show-structure") != "false"
    layout.set("show-structure", "false")
    return changed


@mcp.tool(
    name="tableau_organize_folders",
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Organize Fields into Folders",
    ),
)
async def tableau_organize_folders(params: OrganizeFoldersInput) -> str:
    """Set the fields of a folder in a datasource, creating the folder if needed.

    The list replaces the folder's fields: fields not given leave the folder,
    and the reply names them; an empty list clears it. A field given here
    leaves any other folder it was in, and the reply names that folder.
    Hierarchies in the folder stay.

    Args:
        params: Contains filepath, datasource_name, folder_name, role, field_names.

    Returns:
        str: One line naming the folder, plus a note when the field list was
        grouped by table (Tableau then hides folders), the fields that left
        the folder and the folders the given fields were moved from.

    Raises:
        ToolFailure: If a field is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    # Resolve every field before anything is created
    cols = [
        _find_column_in_ds(ds, field, ignore_case=True) for field in params.field_names
    ]
    missing = [f for f, c in zip(params.field_names, cols, strict=True) if c is None]
    if missing:
        raise ToolFailure(
            f"Field(s) not found in datasource '{ds_caption}': {', '.join(missing)}"
        )

    # Folders must live inside <folders-common>, not directly in datasource
    folders_common = ds.find("folders-common")
    if folders_common is None:
        folders_common = _insert_in_ds_order(ds, "folders-common")

    target_folder = None
    for folder in folders_common.findall("folder"):
        if folder.get("name", "").lower() == params.folder_name.lower():
            target_folder = folder
            break

    if target_folder is None:
        target_folder = etree.SubElement(folders_common, "folder")
        target_folder.set("name", params.folder_name)
        # Note: Tableau's <folder> inside <folders-common> does NOT use a 'role' attribute

    # Internal names, already bracketed; each field once, in the order given
    new_names = list(dict.fromkeys(c.get("name", "") for c in cols if c is not None))
    display = {
        c.get("name", ""): c.get("caption") or c.get("name", "").strip("[]")
        for c in ds.iter("column")
        if c.get("role")
    }
    left: list[str] = []
    moved_from: dict[str, list[str]] = {}
    # Only field entries are touched: hierarchies (drillpath) stay
    for folder in folders_common.findall("folder"):
        for item in folder.findall("folder-item[@type='field']"):
            name = item.get("name", "")
            shown = display.get(name, name.strip("[]"))
            if folder is target_folder:
                folder.remove(item)
                if name not in new_names:
                    left.append(shown)
            elif name in new_names:
                folder.remove(item)
                moved_from.setdefault(folder.get("name", ""), []).append(shown)

    for name in new_names:
        item = etree.SubElement(target_folder, "folder-item")
        item.set("name", name)
        item.set("type", "field")
    showed_tables = _show_folders(ds)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Set folder '{params.folder_name}'.",
        "The field list is no longer grouped by table." if showed_tables else "",
        f"No longer in this folder: {', '.join(left)}." if left else "",
        *(
            f"Moved from folder '{old}': {', '.join(fields)}."
            for old, fields in moved_from.items()
        ),
    )


class AddTableCalculationInput(BaseModel):
    """Input for adding a table calculation field to a datasource."""

    filepath: WorkbookPath
    field_name: str = Field(
        ...,
        description="Name for the table calculation field (e.g., 'Running Total Sales')",
    )
    formula: str = Field(
        ...,
        description="Tableau formula: e.g., 'RUNNING_SUM(SUM([Sales]))', 'WINDOW_AVG(SUM([Profit]))', 'TOTAL(SUM([Sales]))'",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )
    addressing: str | None = Field(
        default=None,
        description="Table calc addressing: comma-separated field names for 'compute using' (e.g., 'Category,Region')",
    )


@mcp.tool(
    name="tableau_add_table_calculation",
    description=(
        "Add a table calculation field (running totals, window averages, "
        "percent of total, rank, moving average, etc.). "
        "Common functions: RUNNING_SUM, RUNNING_AVG, WINDOW_SUM, WINDOW_AVG, "
        "TOTAL, RANK, INDEX, FIRST, LAST, LOOKUP, SIZE, PREVIOUS_VALUE."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_add_table_calculation(params: AddTableCalculationInput) -> str:
    """Add a table calculation field to a datasource.

    Returns:
        One line with the field's caption and internal name, plus any warnings.

    Raises:
        ToolFailure: If the formula can't be stored, the name is used or an
            addressing field is not found; the message says why.
    """
    _check_formula(params.formula)
    tree = _parse_workbook_for_edit(params.filepath)
    target_ds, ds_caption = _find_datasource(tree, params.datasource_name)
    new = _prepare_new_field(
        tree.getroot(), target_ds, ds_caption, params.field_name, params.formula
    )

    # Resolve the addressing fields before the column is inserted
    addr_fields = (
        [f.strip() for f in params.addressing.split(",") if f.strip()]
        if params.addressing
        else []
    )
    addr_cols = [
        _find_column_in_ds(target_ds, f, ignore_case=True) for f in addr_fields
    ]
    missing = [f for f, c in zip(addr_fields, addr_cols, strict=True) if c is None]
    if missing:
        raise ToolFailure(
            f"Field(s) not found in datasource '{ds_caption}': {', '.join(missing)}"
        )
    ds_name = target_ds.get("name", "")
    # The stored name is written unchanged: it may hold an escaped ] or two parts
    addr_refs = [f"[{ds_name}].{c.get('name', '')}" for c in addr_cols if c is not None]

    # Create the table calculation column
    col = _insert_in_ds_order(target_ds, "column")
    col.set("caption", new.caption)
    col.set("datatype", "real")
    col.set("name", new.internal_name)
    col.set("role", "measure")
    col.set("type", "quantitative")

    calc = etree.SubElement(col, "calculation")
    calc.set("class", "tableau")
    calc.set("formula", new.formula)

    # Table calc addressing: one field as ordering-field, several as <order>
    if addr_refs:
        table_calc = etree.SubElement(calc, "table-calc")
        table_calc.set("ordering-type", "Field")
        if len(addr_refs) == 1:
            table_calc.set("ordering-field", addr_refs[0])
        else:
            for ref in addr_refs:
                etree.SubElement(table_calc, "order").set("field", ref)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added table calculation '{new.caption}' ({new.internal_name}).",
        *(f"Warning: {text}" for text in new.warnings),
    )
