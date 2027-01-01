"""MCP tool that shows one part of a workbook's XML with secrets hidden."""

import re

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.datasource_info import _CONNECTION_ATTRS, _shown_value
from tableau_local_mcp.describe.datasources import _datasource_names
from tableau_local_mcp.fingerprints import fingerprint_names
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.reply_stop import STOP_CHARS, STOP_LINES, _quoted
from tableau_local_mcp.sheet_lookup import _dashboard_named, _worksheet_named
from tableau_local_mcp.state import context
from tableau_local_mcp.twb_writer import indent_copy, numbered_text
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook, _tree_hash

_HIDDEN = "(hidden)"
# The mark of a feature-gated name; both branches name the same element or attribute
_FCP_PREFIX = re.compile(r"_\.fcp\..+?\.(?:true|false)\.\.\.")
# What the server's reply limit keeps of one line
_LINE_LIMIT = 4_000
# Room for the notes before and after the XML lines
_NOTE_CHARS = 500
_NOTE_LINES = 3

_PART_INPUTS = ("worksheet_name", "dashboard_name", "data_source_name", "part")


def _local(name: str) -> str:
    """Return a tag or attribute name without its namespace and feature prefix.

    Returns:
        The plain name.
    """
    return _FCP_PREFIX.sub("", name.rpartition("}")[2])


def _allowed(attr: str, value: str) -> str:
    """Return what may be shown of a value that has to pass the connection rules.

    Returns:
        The value as _shown_value shows it; "(hidden)" when nothing of it may be
        shown.
    """
    shown = _shown_value(attr, value)
    return _HIDDEN if value and not shown else shown


def _hide(root: etree._Element) -> None:
    """Replace every value that may hold a secret, in place; only call it on a copy.

    Only attribute values change, so the written lines stay those of the workbook.
    """
    for element in root.iter("*"):
        tag = _local(str(element.tag))
        parent = element.getparent()
        for key, value in element.attrib.items():
            name, attr = str(key), _local(str(key))
            if tag == "connection":
                element.set(
                    name,
                    (
                        _allowed(attr, str(value))
                        if attr in _CONNECTION_ATTRS
                        else _HIDDEN
                    ),
                )
            elif tag == "repository-location" or (
                tag == "named-connection" and attr == "caption"
            ):
                element.set(name, _allowed(attr, str(value)))
            elif attr == "value" and (
                tag == "customization"
                or (
                    tag == "setting"
                    and parent is not None
                    and _local(str(parent.tag)) == "instance-settings"
                )
            ):
                element.set(name, _HIDDEN)
    for name in fingerprint_names(root):
        if name in root.attrib:
            root.set(name, _HIDDEN)


class ReadXmlInput(ToolInput):
    """Input for showing one part of a workbook's XML."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    worksheet_name: str | None = Field(default=None, description="Worksheet to show")
    dashboard_name: str | None = Field(
        default=None, description="Dashboard or story to show"
    )
    data_source_name: str | None = Field(
        default=None, description="Datasource caption or name, or Parameters"
    )
    part: str | None = Field(
        default=None, description="Top-level element by XML name, e.g. windows"
    )
    first_line: int | None = Field(
        default=None, ge=1, description="Line to continue a cut reply from"
    )


def _datasources_named(root: etree._Element, name: str) -> list[etree._Element]:
    """Find the datasources with this caption or internal name, exactly, then in any case.

    Returns:
        The top-level <datasource> elements.

    Raises:
        ToolFailure: If none matches; the message lists them.
    """
    sources = root.findall("./datasources/datasource")
    exact = [d for d in sources if name in (d.get("caption"), d.get("name"))]
    wanted = name.lower()
    found = exact or [
        d
        for d in sources
        if wanted in (d.get("caption", "").lower(), d.get("name", "").lower())
    ]
    if not found:
        listed = ", ".join(map(_quoted, _datasource_names(root).values())) or "(none)"
        raise ToolFailure(f"Datasource '{name}' not found. Available: {listed}")
    return found


def _find_part(root: etree._Element, params: ReadXmlInput) -> list[etree._Element]:
    """Find the elements of the one part the input names.

    Returns:
        The elements in document order.

    Raises:
        ToolFailure: If the workbook has no such part; the message lists what it has.
    """
    if params.worksheet_name:
        return [_worksheet_named(root, params.worksheet_name)]
    if params.dashboard_name:
        return [_dashboard_named(root, params.dashboard_name)]
    if params.data_source_name:
        return _datasources_named(root, params.data_source_name)
    children = list(root.iterchildren("*"))
    found = [c for c in children if _local(str(c.tag)) == params.part]
    if not found:
        parts = ", ".join(dict.fromkeys(_local(str(c.tag)) for c in children))
        raise ToolFailure(f"No part '{params.part}'. Parts: {parts or '(none)'}")
    return found


def _cut(texts: list[str]) -> int:
    """Tell how many entries fit one reply; the first one always does.

    Returns:
        The number of entries to keep.
    """
    chars = 0
    for count, text in enumerate(texts):
        chars += min(len(text), _LINE_LIMIT) + 1
        too_many = count + 1 > STOP_LINES - _NOTE_LINES
        if count and (too_many or chars > STOP_CHARS - _NOTE_CHARS):
            return count
    return len(texts)


def _long_line_note(numbers: list[int]) -> str:
    """Say which shown lines the reply limit cuts.

    Returns:
        The sentence.
    """
    if len(numbers) == 1:
        subject, rest = f"Line {numbers[0]} is", "it"
    else:
        subject, rest = f"Lines {', '.join(map(str, numbers))} are", "each"
    return (
        f"{subject} over {_LINE_LIMIT:,} characters: the rest of {rest} after the "
        f"first {_LINE_LIMIT:,} characters is cut off and first_line can't show it."
    )


@mcp.tool(
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True),
)
async def read_xml(params: ReadXmlInput) -> str:
    """Show the XML of one part of a .twb or .twbx, written in Tableau's style.

    Use it only if the other tools don't show what is needed. Name exactly one of
    worksheet_name, dashboard_name, data_source_name or part. Secrets are hidden. A
    long result is cut; first_line continues it.

    Returns:
        The XML lines, with notes on unsaved edits, over-long lines and the cut.

    Raises:
        ToolFailure: If not exactly one part is named, the workbook has no such part,
            or first_line is past its end.
    """
    if sum(bool(getattr(params, name)) for name in _PART_INPUTS) != 1:
        raise ToolFailure(f"Give exactly one of {', '.join(_PART_INPUTS)}.")
    tree = _parse_workbook(params.file_path)
    shown = indent_copy(tree)
    _hide(shown.getroot())
    lines, spans = numbered_text(shown)
    numbers = [
        number
        for element in _find_part(shown.getroot(), params)
        for number in range(spans[element][0], spans[element][1] + 1)
    ]
    entries = [(n, lines[n - 1]) for n in numbers if n >= (params.first_line or 1)]
    if not entries:
        raise ToolFailure(
            f"No line from {params.first_line} on: the part's last line is {numbers[-1]}."
        )
    kept = entries[: _cut([text for _, text in entries])]

    reply: list[str] = []
    if _tree_hash(tree) != context.disk_state[_check_path(params.file_path)][1]:
        reply.append("Includes unsaved edits.")
    if long := [n for n, text in kept if len(text) > _LINE_LIMIT]:
        reply.append(_long_line_note(long))
    reply += [text for _, text in kept]
    if len(kept) < len(entries):
        last = kept[-1][0]
        reply.append(
            f"lines {kept[0][0]}-{last} of {numbers[-1]} shown; "
            f"continue with first_line={entries[len(kept)][0]}"
        )
    return "\n".join(reply)
