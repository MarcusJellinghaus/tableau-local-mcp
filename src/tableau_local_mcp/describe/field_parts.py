"""Readers of the field parts beside name and type, for the tools and the command.

The parts are the hidden flag, description, aliases, folder, group members and the
fields a table calculation computes along. They read the top-level datasource's own
columns, never the copies in <datasource-dependencies>, which can differ. Every list
is sorted by value, so that the order in the file doesn't change the description.
"""

from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.dashboard_layout_xml import _runs_text
from tableau_local_mcp.describe.data_sources import FieldInfo, _read_fields
from tableau_local_mcp.describe.markdown_sheets import _readable_text
from tableau_local_mcp.describe.sheets import _compute_using
from tableau_local_mcp.field_columns import _datasource_fields
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.formula_text import _split_chain, _unbracket
from tableau_local_mcp.hierarchy_xml import (
    _hierarchies,
    _hierarchy_fields,
    _hierarchy_of,
    _hierarchy_text,
)
from tableau_local_mcp.reply_stop import _quoted, _wrap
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


def _folders(ds: etree._Element, item_type: str) -> dict[str, str]:
    """Find the folder of each field or each hierarchy of a datasource.

    A field and a hierarchy may share a name, so one call reads one type only.

    Args:
        ds: The datasource.
        item_type: The type of folder item, ``field`` or ``drillpath``.

    Returns:
        Item name without brackets -> folder name.
    """
    result: dict[str, str] = {}
    for folder in ds.iterfind("folders-common/folder"):
        for item in folder.iterfind("folder-item"):
            if item.get("type") == item_type:
                result[_unbracket(item.get("name", ""))] = folder.get("name", "")
    return result


def _field_parts(ds: etree._Element, fields: list[FieldInfo]) -> dict[str, FieldParts]:
    """Read the hidden flag, description, aliases and folder of each field.

    Returns:
        Field key -> its parts; a field stored only as a raw connection column has
        none of them set.
    """
    cols = _datasource_fields(ds)
    folders = _folders(ds, "field")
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


def _hierarchies_with_folders(ds: etree._Element) -> list[tuple[str, list[str], str]]:
    """Read the hierarchies of a datasource and their folders.

    Returns:
        (name, stored field names in hierarchy order, folder), sorted by name; the
        folder is "" for a hierarchy in none.
    """
    folders = _folders(ds, "drillpath")
    return sorted(
        (
            path.get("name", ""),
            _hierarchy_fields(path),
            folders.get(path.get("name", ""), ""),
        )
        for path in _hierarchies(ds)
    )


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


def _detail_lines(root: etree._Element, ds: etree._Element, key: str) -> list[str]:
    """The details of one field that are set, the lines below its details line.

    list_fields shows these lines. The description is the run text only, never
    a link, with field references by caption; compute using names each field by its
    label in ``ds``, else without brackets. Long alias and member lists wrap at
    ``LINE_CHARS``.

    Returns:
        In this order, the lines that apply: ``hidden``, ``folder: F``,
        ``hierarchy: H (A > B)``, ``description: "D"``, ``aliases (N): v → a, …``,
        one ``group G (N): m, …`` per group, ``group G: all other values`` for
        Tableau's "Other", ``compute using: F, …``; [] when none is set or the field
        has no column.
    """
    col = _datasource_fields(ds).get(key)
    if col is None:
        return []
    lines: list[str] = []
    if col.get("hidden") in _TRUE:
        lines.append("hidden")
    if folder := _folders(ds, "field").get(key, ""):
        lines.append(f"folder: {folder}")
    if (path := _hierarchy_of(ds, col.get("name", ""))) is not None:
        labels = {f.key: f.label for f in _read_fields(ds)}
        lines.append(f"hierarchy: {_hierarchy_text(path, labels)}")
    if desc := _runs_text(col.find("desc")):
        desc = _readable_text(root, desc, _instance_columns(root))
        lines.append(f'description: "{desc}"')
    if aliases := _aliases(col):
        lines += _wrap("aliases", [f"{value} → {alias}" for value, alias in aliases])
    for group, members in _group_members(col):
        lines += _wrap(f"group {group}", members)
    calc = col.find("calculation[@class='categorical-bin']")
    if calc is not None and (other := calc.get("default")) is not None:
        lines.append(f"group {_bare_key(other)}: all other values")
    if using := _compute_using(col.find("calculation/table-calc")):
        labels = {f.key: f.label for f in _read_fields(ds)}
        names = []
        for chain in using:
            split = _split_chain(chain)
            name = _unbracket(split[1] if split is not None else chain)
            names.append(_quoted(labels.get(name, name)))
        lines.append(f"compute using: {', '.join(names)}")
    return lines
