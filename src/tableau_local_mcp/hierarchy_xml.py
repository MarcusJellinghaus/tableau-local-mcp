"""The hierarchies of a datasource: one <drill-path> each, its fields in order."""

from lxml import etree

from tableau_local_mcp.formula_text import _unbracket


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
