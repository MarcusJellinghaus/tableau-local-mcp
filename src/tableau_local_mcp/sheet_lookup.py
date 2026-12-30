"""Find a worksheet by the name a tool was given: exact first, then ignoring case."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure


def _named(elements: list[etree._Element], name: str) -> etree._Element | None:
    """Pick the element called ``name``; an exact match wins over one in another case.

    Returns:
        The element, or None when no name matches in any case.
    """
    exact = next((e for e in elements if e.get("name") == name), None)
    if exact is not None:
        return exact
    wanted = name.lower()
    return next((e for e in elements if e.get("name", "").lower() == wanted), None)


def _worksheet_named(root: etree._Element, name: str) -> etree._Element:
    """Find a worksheet by name, exactly first, then ignoring case.

    Only direct children of ``<worksheets>`` count: a story holds nested
    ``<worksheet>`` elements, which are no sheets of their own.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If no worksheet has the name in any case; the message lists the
            worksheets that exist.
    """
    sheets = root.findall("./worksheets/worksheet")
    found = _named(sheets, name)
    if found is None:
        available = ", ".join(w.get("name", "?") for w in sheets) or "(none)"
        raise ToolFailure(f"Worksheet '{name}' not found. Available: {available}")
    return found
