"""Write a workbook tree in Tableau's XML style and check that the content is unchanged.

Tableau's style: the declaration `<?xml version='1.0' encoding='utf-8' ?>` and a blank line,
single-quoted attributes sorted by name with the namespace declarations last, ` />` for an
empty element, 2-space indentation. Output that matches the style of a file Tableau saved
reproduces that file byte for byte.
"""

import copy
from io import BytesIO
from itertools import accumulate

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

_XML_NS = "http://www.w3.org/XML/1998/namespace"
_INDENT = "  "
_DECLARATION = "<?xml version='1.0' encoding='utf-8' ?>\n\n"

_TEXT_ESCAPES = str.maketrans(
    {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "\r": "&#13;"}
)
# A raw line break or tab in an attribute value would be read back as a space.
_ATTR_ESCAPES = str.maketrans(
    {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&apos;",
        "\r": "&#13;",
        "\n": "&#10;",
        "\t": "&#9;",
    }
)

_CONTENT_CHECK_MESSAGE = (
    "The workbook was not saved: the written XML would not have the same content as "
    "the edited workbook, so nothing was written, the edits are still in memory."
)


def xml_parser() -> etree.XMLParser:
    """Return the parser for workbooks: keeps whitespace and CDATA, resolves no entities, no network.

    Returns:
        A new parser.
    """
    return etree.XMLParser(
        remove_blank_text=False,
        strip_cdata=False,
        resolve_entities=False,
        no_network=True,
    )


def _has_text(value: str | None) -> bool:
    return bool(value and value.strip())


def _indent(elem: etree._Element, level: int) -> None:
    """Indent the element children of `elem` in place; mixed content stays as it is."""
    children = list(elem)
    if not children:
        # An indentation leftover, e.g. after the only child was removed; <run> holds real text.
        if (
            elem.tag != "run"
            and elem.text
            and not elem.text.strip()
            and "\n" in elem.text
        ):
            elem.text = None
        return
    if _has_text(elem.text) or any(
        _has_text(child.tail) or isinstance(child, etree._Entity) for child in children
    ):
        return
    inner = "\n" + _INDENT * (level + 1)
    elem.text = inner
    for child in children:
        child.tail = inner
    children[-1].tail = "\n" + _INDENT * level
    for child in children:
        if isinstance(child.tag, str):
            _indent(child, level + 1)


def indent_copy(tree: etree._ElementTree) -> etree._ElementTree:
    """Return a deep copy of the tree, indented 2 spaces per level.

    Only elements with children and no real text are indented. Whitespace-only text with a
    line break in an element without children (other than `<run>`) is removed.

    Returns:
        The indented copy; `tree` is not changed.
    """
    indented = copy.deepcopy(tree)
    _indent(indented.getroot(), 0)
    return indented


def _qname(name: str, nsmap: dict[str | None, str], attribute: bool) -> str:
    """Return `prefix:local` for a `{uri}local` name, using the prefixes in scope.

    Raises:
        ValueError: If no prefix in scope maps to the name's namespace.
    """
    if not name.startswith("{"):
        return name
    uri, local = name[1:].split("}", 1)
    if uri == _XML_NS:
        return f"xml:{local}"
    if not attribute and nsmap.get(None) == uri:
        return local
    prefixes = sorted(p for p, u in nsmap.items() if p is not None and u == uri)
    if not prefixes:
        raise ValueError(f"No namespace prefix in scope for '{name}'")
    return f"{prefixes[0]}:{local}"


def _attributes(elem: etree._Element) -> str:
    """Return the attributes and own namespace declarations, sorted by name, `xmlns` ones last."""
    nsmap = elem.nsmap
    parent = elem.getparent()
    parent_nsmap = parent.nsmap if parent is not None else {}
    attrs = sorted(
        (_qname(str(key), nsmap, attribute=True), str(value))
        for key, value in elem.attrib.items()
    )
    declarations = sorted(
        ("xmlns" if prefix is None else f"xmlns:{prefix}", uri)
        for prefix, uri in nsmap.items()
        if parent_nsmap.get(prefix) != uri
    )
    return "".join(
        f" {name}='{value.translate(_ATTR_ESCAPES)}'"
        for name, value in attrs + declarations
    )


def _write_node(
    node: etree._Element,
    out: list[str],
    spans: dict[etree._Element, tuple[int, int]] | None = None,
) -> None:
    """Append `node` without its tail to `out`.

    With `spans`, record for each element the index of its first piece in `out` and
    the index after its last one.
    """
    if isinstance(node, etree._Comment):
        out.append(f"<!--{node.text or ''}-->")
        return
    if isinstance(node, etree._ProcessingInstruction):
        target = node.target
        if isinstance(target, bytes):
            target = target.decode("utf-8")
        text = node.text
        out.append(f"<?{target} {text}?>" if text else f"<?{target}?>")
        return
    if isinstance(node, etree._Entity):
        out.append(f"&{node.name};")
        return
    start = len(out)
    name = _qname(str(node.tag), node.nsmap, attribute=False)
    out.append(f"<{name}{_attributes(node)}")
    text = node.text
    children = list(node)
    if not text and not children:
        out.append(" />")
    else:
        out.append(">")
        if text:
            out.append(text.translate(_TEXT_ESCAPES))
        for child in children:
            _write_node(child, out, spans)
            if child.tail:
                out.append(child.tail.translate(_TEXT_ESCAPES))
        out.append(f"</{name}>")
    if spans is not None:
        spans[node] = (start, len(out))


def _pieces(
    tree: etree._ElementTree,
    spans: dict[etree._Element, tuple[int, int]] | None = None,
) -> list[str]:
    r"""Return the written file as pieces to join, with "\n" line endings.

    `spans` is filled as by `_write_node`.
    """
    root = tree.getroot()
    out = [_DECLARATION]
    for sibling in reversed(list(root.itersiblings(preceding=True))):
        _write_node(sibling, out)
        out.append("\n")
    _write_node(root, out, spans)
    for sibling in root.itersiblings():
        out.append("\n")
        _write_node(sibling, out)
    out.append("\n")
    return out


def numbered_text(
    tree: etree._ElementTree,
) -> tuple[list[str], dict[etree._Element, tuple[int, int]]]:
    """Return the written lines of the tree as it is, and where each element is.

    Returns:
        The lines without line endings, and each element's first and last line
        (1-based).
    """
    spans: dict[etree._Element, tuple[int, int]] = {}
    out = _pieces(tree, spans)
    # line_at[i] is the line on which out[i] starts
    line_at = list(accumulate((piece.count("\n") for piece in out), initial=1))
    lines = "".join(out).removesuffix("\n").split("\n")
    return lines, {
        element: (line_at[start], line_at[end])
        for element, (start, end) in spans.items()
    }


def serialize(tree: etree._ElementTree, newline: str) -> bytes:
    r"""Write the tree in Tableau's XML style.

    Args:
        tree: The tree to write, as it is (no indentation added).
        newline: The line ending, "\n" or "\r\n".

    Returns:
        The UTF-8 bytes, ending in a line break.
    """
    # Attribute values hold no raw line break (escaped as &#10;), so only text and
    # the markup between elements change.
    text = "".join(_pieces(tree))
    if newline == "\r\n":
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8")


def source_newline(source: bytes) -> str:
    r"""Return the line ending of the first line of `source`.

    Returns:
        "\r\n" if the first line ends in CR LF, else "\n".
    """
    first, sep, _ = source.partition(b"\n")
    return "\r\n" if sep and first.endswith(b"\r") else "\n"


def workbook_bytes(tree: etree._ElementTree, source: bytes) -> bytes:
    """Return the file content for `tree`: indented, in Tableau's style, with the line ending of `source`.

    The output is parsed again and compared (c14n2) with the indented copy, so the writer
    never changes the content.

    Args:
        tree: The workbook tree to write; not changed.
        source: The bytes of the workbook file as it is on disk.

    Returns:
        The UTF-8 bytes to write.

    Raises:
        ToolFailure: If the written bytes parse to other content than the indented copy.
    """
    indented = indent_copy(tree)
    data = serialize(indented, source_newline(source))
    try:
        reparsed = etree.parse(BytesIO(data), xml_parser())
    except etree.XMLSyntaxError as e:
        raise ToolFailure(_CONTENT_CHECK_MESSAGE) from e
    if etree.tostring(reparsed, method="c14n2") != etree.tostring(
        indented, method="c14n2"
    ):
        raise ToolFailure(_CONTENT_CHECK_MESSAGE)
    return data
