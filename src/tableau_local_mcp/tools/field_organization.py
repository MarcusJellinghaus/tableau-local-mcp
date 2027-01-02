"""MCP tools that add value aliases, field folders and hierarchies."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_lookup import _find_set
from tableau_local_mcp.formula_fields import _parameters_ds
from tableau_local_mcp.hierarchy_xml import (
    _find_hierarchy,
    _hierarchies,
    _hierarchy_fields,
    _new_hierarchy,
    _refuse_in_hierarchy,
    _remove_hierarchy,
    _set_hierarchy_fields,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.value_keys import _bare_key, _value_key
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _find_column_in_ds, _find_datasource
from tableau_local_mcp.xml_order import _insert_after_last, _insert_in_ds_order

# Children of a <column> that come before its <aliases>
_ALIASES_PRECEDING = ("server-captions", "calculation", "utility-members")


class AddAliasInput(ToolInput):
    """Input for adding aliases (renaming field values) to a field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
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
    annotations=ToolAnnotations(
        title="Add Aliases to a Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def add_alias(params: AddAliasInput) -> str:
    """Add, change or remove aliases (display names for values) of a field.

    Existing aliases are kept; only the values given change. Giving a value
    itself as its alias (North → North) removes that alias. Values are
    matched exactly, so North → north sets an alias.

    Example: Rename 'Standard Class' to 'Standard', 'First Class' to 'Express'.

    Args:
        params: Contains file_path, data_source_name, field_name, and aliases dict.

    Returns:
        str: One line naming the field, plus the values given to remove that had
        no alias.

    Raises:
        ToolFailure: If the field is not found or the aliases are missing or not
            text; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    target_col = _editable_column(ds, params.field_name, ignore_case=True)
    if target_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
            f" {_FIELD_NAMES_HINT}"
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

    _store_workbook(params.file_path, tree)
    return _reply(
        f"Updated aliases of '{params.field_name}'.",
        f"No alias to remove: {', '.join(absent)}." if absent else "",
    )


class ModifyFolderInput(ToolInput):
    """Input for creating/managing field folders in a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    folder_name: str = Field(
        ..., description="Name of the folder to create or update", min_length=1
    )
    field_names: list[str] = Field(
        ..., description="List of field names to include in this folder"
    )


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


def _display_names(ds: etree._Element) -> dict[str, str]:
    """Name the fields of a datasource as a reply shows them.

    Returns:
        Stored name -> caption, else the name without brackets.
    """
    return {
        c.get("name", ""): c.get("caption") or c.get("name", "").strip("[]")
        for c in ds.iter("column")
        if c.get("role")
    }


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Organize Fields into Folders",
    ),
)
async def modify_folder(params: ModifyFolderInput) -> str:
    """Set the fields of a folder in a datasource, creating the folder if needed.

    The list replaces the folder's fields: fields not given leave the folder,
    and the reply names them; an empty list clears it. A field given here
    leaves any other folder it was in, and the reply names that folder.
    Hierarchies in the folder stay. A field in a hierarchy is refused.

    Args:
        params: Contains file_path, data_source_name, folder_name, field_names.

    Returns:
        str: One line naming the folder, plus a note when the field list was
        grouped by table (Tableau then hides folders), the fields that left
        the folder and the folders the given fields were moved from.

    Raises:
        ToolFailure: If a field is not found or is in a hierarchy; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    # Resolve every field before anything is created
    cols = [
        _find_column_in_ds(ds, field, ignore_case=True) for field in params.field_names
    ]
    missing = [f for f, c in zip(params.field_names, cols, strict=True) if c is None]
    if missing:
        raise ToolFailure(
            f"Field(s) not found in datasource '{ds_caption}': {', '.join(missing)}."
            f" {_FIELD_NAMES_HINT}"
        )
    for field, col in zip(params.field_names, cols, strict=True):
        if col is not None:
            _refuse_in_hierarchy(ds, col.get("name", ""), field)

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
    display = _display_names(ds)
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

    _store_workbook(params.file_path, tree)
    return _reply(
        f"Set folder '{params.folder_name}'.",
        "The field list is no longer grouped by table." if showed_tables else "",
        f"No longer in this folder: {', '.join(left)}." if left else "",
        *(
            f"Moved from folder '{old}': {', '.join(fields)}."
            for old, fields in moved_from.items()
        ),
    )


class ModifyHierarchyInput(ToolInput):
    """Input for creating, changing and removing a hierarchy of a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    hierarchy_name: str = Field(
        ..., description="Name of the hierarchy to create or change", min_length=1
    )
    field_names: list[str] = Field(
        ..., description="Dimensions from top to bottom; [] removes the hierarchy"
    )


def _hierarchy_field(
    root: etree._Element, ds: etree._Element, ds_caption: str, name: str
) -> str:
    """Find a field a hierarchy can hold: a dimension of the datasource.

    Returns:
        The field's bracketed stored name.

    Raises:
        ToolFailure: If the name is a set, a parameter, a measure or unknown.
    """
    col = _find_column_in_ds(ds, name, ignore_case=True)
    if col is not None:
        if col.get("role") == "measure":
            raise ToolFailure(
                f"'{name}' is a measure; a hierarchy holds only dimensions."
            )
        return col.get("name", "")
    if _find_set(ds, name) is not None:
        raise ToolFailure(f"'{name}' is a set; a hierarchy holds only dimensions.")
    parameters = _parameters_ds(root)
    if parameters is not None and (
        _find_column_in_ds(parameters, name, ignore_case=True) is not None
    ):
        raise ToolFailure(
            f"'{name}' is a parameter; a hierarchy holds only dimensions."
        )
    raise ToolFailure(
        f"Field '{name}' not found in datasource '{ds_caption}'. {_FIELD_NAMES_HINT}"
    )


def _move_into_hierarchy(
    ds: etree._Element, path: etree._Element, stored: list[str]
) -> list[str]:
    """Take fields out of their folders and other hierarchies.

    A field is in one place only. A hierarchy that loses its last field is removed.

    Args:
        ds: The datasource.
        path: The hierarchy the fields go into.
        stored: The fields' bracketed stored names.

    Returns:
        The notes of the reply that name each move and removed hierarchy.
    """
    display = _display_names(ds)
    notes: list[str] = []
    for folder in ds.findall("folders-common/folder"):
        items = [
            item
            for item in folder.findall("folder-item[@type='field']")
            if item.get("name", "") in stored
        ]
        for item in items:
            folder.remove(item)
        if items:
            shown = ", ".join(
                display.get(name, name.strip("[]"))
                for name in (item.get("name", "") for item in items)
            )
            notes.append(f"Moved from folder '{folder.get('name', '')}': {shown}.")
    for other in _hierarchies(ds):
        fields = _hierarchy_fields(other)
        moved = [name for name in fields if name in stored]
        if other is path or not moved:
            continue
        label = other.get("name", "")
        shown = ", ".join(display.get(name, name.strip("[]")) for name in moved)
        notes.append(f"Moved from hierarchy '{label}': {shown}.")
        kept = [name for name in fields if name not in stored]
        if kept:
            _set_hierarchy_fields(other, kept)
        else:
            _remove_hierarchy(ds, other)
            notes.append(f"Removed hierarchy '{label}': it has no field left.")
    return notes


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Create or Change a Hierarchy",
    ),
)
async def modify_hierarchy(params: ModifyHierarchyInput) -> str:
    """Set the fields of a hierarchy (drill path), creating the hierarchy if needed.

    The list replaces the hierarchy's fields, from top to bottom; an empty list
    removes the hierarchy, not its fields. Only dimensions are accepted. A field
    given here leaves its folder or other hierarchy, and the reply names it.

    Args:
        params: Contains file_path, data_source_name, hierarchy_name, field_names.

    Returns:
        str: One line naming the hierarchy, plus the fields moved from a folder
        or another hierarchy and the hierarchies removed because they emptied.

    Raises:
        ToolFailure: If a field is a set, parameter, measure or not found, or the
            hierarchy to remove doesn't exist; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    stored = list(
        dict.fromkeys(
            _hierarchy_field(tree.getroot(), ds, ds_caption, name)
            for name in params.field_names
        )
    )
    path = _find_hierarchy(ds, params.hierarchy_name)

    if not stored:
        if path is None:
            names = ", ".join(p.get("name", "") for p in _hierarchies(ds))
            existing = (
                f"Hierarchies: {names}."
                if names
                else "The datasource has no hierarchy."
            )
            raise ToolFailure(
                f"Hierarchy '{params.hierarchy_name}' not found. {existing}"
            )
        name = path.get("name", "")
        _remove_hierarchy(ds, path)
        _store_workbook(params.file_path, tree)
        return _reply(f"Removed hierarchy '{name}'.")

    if path is None:
        path = _new_hierarchy(ds, params.hierarchy_name)
    notes = _move_into_hierarchy(ds, path, stored)
    _set_hierarchy_fields(path, stored)
    _store_workbook(params.file_path, tree)
    return _reply(f"Set hierarchy '{path.get('name', '')}'.", *notes)
