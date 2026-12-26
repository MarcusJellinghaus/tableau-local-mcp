"""MCP tools that add value aliases, field folders and table calculations."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _insert_after_last,
    _insert_in_ds_order,
)

# Children of a <column> that come before its <aliases>
_ALIASES_PRECEDING = ("server-captions", "calculation", "utility-members")


class AddAliasInput(BaseModel):
    """Input for adding aliases (renaming field values) to a field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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


def _alias_key(value: str, datatype: str) -> str:
    """Write an alias key the way Tableau does for the field's datatype.

    Returns:
        ``"value"`` for strings, ``#value#`` for dates, else the value as is.
    """
    if datatype == "string":
        return f'"{value}"'
    if datatype in ("date", "datetime"):
        return f"#{value}#"
    return value


def _bare_key(key: str) -> str:
    """Remove one surrounding pair of '"' or '#' so keys compare by value.

    Returns:
        The key without its surrounding pair, or unchanged if it has none.
    """
    if len(key) >= 2 and key[0] == key[-1] and key[0] in '"#':
        return key[1:-1]
    return key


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
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, and aliases dict.

    Returns:
        str: Confirmation with alias details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        target_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
        if target_col is None:
            return (
                f"Error: Field '{params.field_name}' not found in datasource "
                f"'{ds_caption}'."
            )

        if not params.aliases:
            return "Error: No aliases given."
        not_text = [str(k) for k, v in params.aliases.items() if not isinstance(v, str)]
        if not_text:
            return f"Error: Alias values must be text: {', '.join(not_text)}"

        dtype = target_col.get("datatype", "string")
        # An lxml element without children is falsy, so compare with None
        aliases_elem = target_col.find("aliases")
        if aliases_elem is None:
            # The schema allows no 'enabled' attribute on a column's <aliases>
            aliases_elem = _insert_after_last(
                target_col, etree.Element("aliases"), _ALIASES_PRECEDING
            )

        set_: list[str] = []
        removed: list[str] = []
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
                (removed if matches else absent).append(f"'{original}'")
                continue
            alias_elem = etree.Element("alias")
            # Tableau writes key before value
            alias_elem.set("key", _alias_key(original, dtype))
            alias_elem.set("value", alias)
            aliases_elem.insert(pos, alias_elem)
            set_.append(f"'{original}' → '{alias}'")

        if not aliases_elem.findall("alias"):
            target_col.remove(aliases_elem)

        _store_workbook(params.filepath, tree)
        lines = [
            f"- **{label}:** {', '.join(items)}\n"
            for label, items in (
                ("Set", set_),
                ("Removed", removed),
                ("No alias to remove", absent),
            )
            if items
        ]
        return (
            f"Successfully updated aliases in datasource '{ds_caption}':\n\n"
            f"- **Field:** {params.field_name}\n"
            + "".join(lines)
            + "\n**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding aliases: {type(e).__name__}: {e}"


class OrganizeFoldersInput(BaseModel):
    """Input for creating/managing field folders in a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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


@mcp.tool(
    name="tableau_organize_folders",
    annotations=ToolAnnotations(
        title="Organize Fields into Folders",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_organize_folders(params: OrganizeFoldersInput) -> str:
    """Set the fields of a folder in a datasource, creating the folder if needed.

    The list replaces the folder's fields: fields not given leave the folder,
    and the reply names them; an empty list clears it. A field given here
    leaves any other folder it was in, and the reply names that folder.
    Hierarchies in the folder stay.

    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, folder_name, role, field_names.

    Returns:
        str: Confirmation with folder details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Resolve every field before anything is created
        cols = [
            _find_column_in_ds(ds, field, ignore_case=True)
            for field in params.field_names
        ]
        missing = [
            f for f, c in zip(params.field_names, cols, strict=True) if c is None
        ]
        if missing:
            return (
                f"Error: Field(s) not found in datasource '{ds_caption}': "
                f"{', '.join(missing)}"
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
        new_names = list(
            dict.fromkeys(c.get("name", "") for c in cols if c is not None)
        )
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

        _store_workbook(params.filepath, tree)
        shown_fields = [display.get(n, n.strip("[]")) for n in new_names]
        lines = [
            f"- **Fields ({len(new_names)}):** {', '.join(shown_fields) or 'none'}\n"
        ]
        if left:
            lines.append(f"- **No longer in this folder:** {', '.join(left)}\n")
        lines.extend(
            f"- **Moved from folder '{old}':** {', '.join(fields)}\n"
            for old, fields in moved_from.items()
        )
        return (
            f"Successfully organized folder in datasource '{ds_caption}':\n\n"
            f"- **Folder:** {params.folder_name}\n"
            + "".join(lines)
            + "\n**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error organizing folders: {type(e).__name__}: {e}"


class AddTableCalculationInput(BaseModel):
    """Input for adding a table calculation field to a datasource."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
)
async def tableau_add_table_calculation(params: AddTableCalculationInput) -> str:
    """Add a table calculation field to a datasource.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        target_ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Check for duplicate
        for existing in target_ds.findall("column"):
            if existing.get("caption") == params.field_name:
                return f"Error: Field '{params.field_name}' already exists."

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
            return (
                f"Error: Field(s) not found in datasource '{ds_caption}': "
                f"{', '.join(missing)}"
            )
        ds_name = target_ds.get("name", "")
        addr_refs = [
            f"[{ds_name}].[{c.get('name', '').strip('[]')}]"
            for c in addr_cols
            if c is not None
        ]

        # Create the table calculation column
        safe_name = "Calculation_TC_" + params.field_name.replace(" ", "_").replace(
            "/", "_"
        )
        col = _insert_in_ds_order(target_ds, "column")
        col.set("caption", params.field_name)
        col.set("datatype", "real")
        col.set("name", f"[{safe_name}]")
        col.set("role", "measure")
        col.set("type", "quantitative")

        calc = etree.SubElement(col, "calculation")
        calc.set("class", "tableau")
        calc.set("formula", params.formula)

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
        return (
            f"✅ Created table calculation **{params.field_name}**\n\n"
            f"**Formula:** `{params.formula}`\n"
            + (f"**Addressing:** {params.addressing}\n" if params.addressing else "")
            + "\n**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
