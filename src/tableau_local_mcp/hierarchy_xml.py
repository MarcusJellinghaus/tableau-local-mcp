"""The hierarchies of a datasource: one <drill-path> each, its fields in order."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _hierarchies(ds: etree._Element) -> list[etree._Element]:
    """Find the hierarchies of a datasource.

    Returns:
        The <drill-path> elements, in file order.
    """
    return ds.findall("drill-paths/drill-path")


def _hierarchy_fields(path: etree._Element) -> list[str]:
    """Read the fields of a hierarchy.

    Returns:
        The bracketed stored names, in hierarchy order.
    """
    return [(field.text or "").strip() for field in path.iterfind("field")]


def _hierarchy_of(ds: etree._Element, stored: str) -> etree._Element | None:
    """Find the hierarchy that holds a field.

    Args:
        ds: The datasource.
        stored: The field's bracketed stored name.

    Returns:
        The first <drill-path> with the field, or None.
    """
    return next(
        (path for path in _hierarchies(ds) if stored in _hierarchy_fields(path)), None
    )


def _hierarchy_text(path: etree._Element, labels: dict[str, str]) -> str:
    """Write a hierarchy's name and path.

    Args:
        path: The <drill-path>.
        labels: Field name without brackets -> the name to show.

    Returns:
        ``Geo (Region > Product)``; a field without a label shows its stored name
        without brackets.
    """
    keys = [_unbracket(stored) for stored in _hierarchy_fields(path)]
    shown = " > ".join(labels.get(key, key) for key in keys)
    return f"{path.get('name', '')} ({shown})"


def _is_hierarchy_item(elem: etree._Element) -> bool:
    """Tell whether an element is the folder entry of a hierarchy.

    Its name is the hierarchy's, so it refers to no field of the same name.

    Returns:
        True for a <folder-item type='drillpath'>.
    """
    return elem.tag == "folder-item" and elem.get("type") == "drillpath"


def _refuse_in_hierarchy(ds: etree._Element, stored: str, label: str) -> None:
    """Refuse a change that a field in a hierarchy can't take: a folder or a measure.

    Args:
        ds: The datasource.
        stored: The field's bracketed stored name.
        label: The field's name in the message.

    Raises:
        ToolFailure: If a hierarchy holds the field.
    """
    path = _hierarchy_of(ds, stored)
    if path is not None:
        raise ToolFailure(
            f"'{label}' is in hierarchy '{path.get('name', '')}', which takes only"
            " dimensions that are in no folder. Take it out of the hierarchy with"
            " modify_hierarchy first."
        )


def _find_hierarchy(ds: etree._Element, name: str) -> etree._Element | None:
    """Find a hierarchy by name: exact, else ignoring case.

    Returns:
        The <drill-path>, or None.
    """
    paths = _hierarchies(ds)
    exact = next((path for path in paths if path.get("name") == name), None)
    if exact is not None:
        return exact
    wanted = name.lower()
    return next((p for p in paths if p.get("name", "").lower() == wanted), None)


def _new_hierarchy(ds: etree._Element, name: str) -> etree._Element:
    """Add a hierarchy without fields, creating <drill-paths> at its place.

    Returns:
        The new <drill-path>.
    """
    holder = ds.find("drill-paths")
    if holder is None:
        holder = _insert_in_ds_order(ds, "drill-paths")
    return etree.SubElement(holder, "drill-path", name=name)


def _set_hierarchy_fields(path: etree._Element, stored: list[str]) -> None:
    """Replace the fields of a hierarchy; the schema wants them before <desc>.

    Args:
        path: The <drill-path>.
        stored: The fields' bracketed stored names, in hierarchy order.
    """
    for field in path.findall("field"):
        path.remove(field)
    for position, name in enumerate(stored):
        field = etree.Element("field")
        field.text = name
        path.insert(position, field)


def _remove_hierarchy(ds: etree._Element, path: etree._Element) -> None:
    """Remove a hierarchy with its folder entry, and <drill-paths> when it empties."""
    name = path.get("name", "")
    for item in ds.findall("folders-common/folder/folder-item[@type='drillpath']"):
        parent = item.getparent()
        if parent is not None and _unbracket(item.get("name", "")) == name:
            parent.remove(item)
    holder = path.getparent()
    if holder is None:
        return
    holder.remove(path)
    if holder.find("drill-path") is None:
        ds.remove(holder)
