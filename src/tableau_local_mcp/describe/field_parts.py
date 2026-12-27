"""Readers of the field parts only the command shows: hidden flag, description, aliases, folder, group members.

They read the top-level datasource's own columns, never the copies in
<datasource-dependencies>, which can differ. Every list is sorted by value, so that
the order in the file doesn't change the description.
"""

from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.dashboard_layout_xml import _runs_text
from tableau_local_mcp.describe.datasources import FieldInfo
from tableau_local_mcp.field_columns import _datasource_fields
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.value_keys import _bare_key

# The XSD's xs:boolean: Tableau writes "true", "1" is valid too
_TRUE = ("true", "1")


@dataclass(frozen=True)
class FieldParts:
    """The parts of one field that the data pane shows besides its name and type."""

    hidden: bool
    # The run text of <desc> on one line; "" when none
    description: str
    # (value, alias), sorted by value
    aliases: list[tuple[str, str]]
    # "" when the field is in no folder
    folder: str


def _aliases(col: etree._Element) -> list[tuple[str, str]]:
    """Read a column's value aliases.

    Only the column's own ``<aliases>`` count; the datasource's
    ``<aliases enabled=…>`` is a switch, not an alias.

    Returns:
        (value, alias) with the value bare, sorted by value; [] for an empty
        ``<aliases/>``.
    """
    return sorted(
        (_bare_key(alias.get("key", "")), alias.get("value", ""))
        for alias in col.iterfind("aliases/alias")
    )


def _folders(ds: etree._Element) -> dict[str, str]:
    """Find the folder of each field and hierarchy of a datasource.

    Returns:
        Item name without brackets -> folder name, for folder items of type
        ``field`` and ``drillpath``.
    """
    result: dict[str, str] = {}
    for folder in ds.iterfind("folders-common/folder"):
        for item in folder.iterfind("folder-item"):
            if item.get("type") in ("field", "drillpath"):
                result[_unbracket(item.get("name", ""))] = folder.get("name", "")
    return result


def _field_parts(ds: etree._Element, fields: list[FieldInfo]) -> dict[str, FieldParts]:
    """Read the hidden flag, description, aliases and folder of each field.

    Returns:
        Field key -> its parts; a field stored only as a raw connection column has
        none of them set.
    """
    cols = _datasource_fields(ds)
    folders = _folders(ds)
    parts: dict[str, FieldParts] = {}
    for field in fields:
        col = cols.get(field.key)
        if col is None:
            continue
        parts[field.key] = FieldParts(
            hidden=col.get("hidden") in _TRUE,
            description=_runs_text(col.find("desc")),
            aliases=_aliases(col),
            folder=folders.get(field.key, ""),
        )
    return parts


def _group_members(col: etree._Element) -> list[tuple[str, list[str]]]:
    """Read the groups of a group field and the values each holds.

    A group is a column with a ``categorical-bin`` calculation; each ``<bin>`` is a
    group, its ``<value>`` children the members.

    Returns:
        (group, members) with bare values, groups and members sorted by value; a
        group without values has no members; [] for any other column.
    """
    calc = col.find("calculation")
    if calc is None or calc.get("class") != "categorical-bin":
        return []
    return sorted(
        (
            _bare_key(group.get("value", "")),
            sorted(_bare_key(value.text or "") for value in group.iterfind("value")),
        )
        for group in calc.iterfind("bin")
    )


def _hierarchies_in_folders(ds: etree._Element) -> list[tuple[str, list[str], str]]:
    """Read the hierarchies of a datasource that are in a folder.

    Returns:
        (name, stored field names in hierarchy order, folder), sorted by name.
    """
    folders = _folders(ds)
    found = [
        (
            path.get("name", ""),
            [(field.text or "").strip() for field in path.iterfind("field")],
            folders[path.get("name", "")],
        )
        for path in ds.iterfind("drill-paths/drill-path")
        if path.get("name", "") in folders
    ]
    return sorted(found)


def _parameter_aliases(col: etree._Element) -> list[tuple[str, str]]:
    """Read the aliases of a parameter's values.

    A parameter keeps them in ``<aliases>`` or in the ``alias`` attribute of its
    list ``<member>`` elements; when both give one for a value, ``<aliases>`` wins.

    Returns:
        (value, alias) with the value bare, sorted by value.
    """
    aliases = dict(_aliases(col))
    for member in col.iterfind("members/member"):
        alias = member.get("alias")
        if alias is not None:
            aliases.setdefault(_bare_key(member.get("value", "")), alias)
    return sorted(aliases.items())
