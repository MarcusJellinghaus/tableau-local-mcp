"""MCP tool that shows or searches a workbook's XML with secrets hidden."""

import html
import re
from bisect import bisect_right
from itertools import accumulate
from typing import Annotated

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field, StringConstraints

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.data_source_info import _CONNECTION_ATTRS, _shown_value
from tableau_local_mcp.describe.data_sources import _datasource_names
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
# What a search hit shows of its line
_HIT_CHARS = 200
_BREAKS = str.maketrans("\n\r\t", "   ")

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
    """Input for showing or searching a workbook's XML."""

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
    # Spaces at either end are part of the text to find
    search: Annotated[str, StringConstraints(strip_whitespace=False)] | None = Field(
        default=None,
        min_length=1,
        description="Plain text to find in the workbook, or in the one part named",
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


def _part_labels(
    root: etree._Element, spans: dict[etree._Element, tuple[int, int]]
) -> dict[int, str]:
    """Name the part each line is in, for a search hit.

    Returns:
        Line number -> part; lines outside every top-level element are left out.
    """
    parts = [(child, _local(str(child.tag))) for child in root.iterchildren("*")]
    # The named parts come last, so they override their top-level element
    for kind in ("worksheet", "dashboard"):
        parts += [
            (element, f"{kind} {element.get('name', '?')}")
            for element in root.findall(f"./{kind}s/{kind}")
        ]
    parts += [
        (source, f"data source {source.get('caption') or source.get('name', '?')}")
        for source in root.findall("./datasources/datasource")
    ]
    return {
        number: label
        for element, label in parts
        for number in range(spans[element][0], spans[element][1] + 1)
    }


def _hit(line: str, needle: str) -> str | None:
    """Return what to show of a line that holds the text, ignoring case.

    The line is tried as written, then with its XML escapes resolved.

    Returns:
        The line on one line, shortened around the text; None without a match.
    """
    wanted = needle.casefold()
    shown = line
    if wanted not in shown.casefold():
        shown = html.unescape(line)
    found = shown.casefold().find(wanted)
    if found < 0:
        return None
    # Case folding can lengthen a character, so map the position back
    position = bisect_right(list(accumulate(len(c.casefold()) for c in shown)), found)
    shown = shown.translate(_BREAKS)
    position -= len(shown) - len(shown.lstrip())
    shown = shown.strip()
    if len(shown) <= _HIT_CHARS:
        return shown
    before = max(0, (_HIT_CHARS - len(needle)) // 2)
    start = max(0, min(position - before, len(shown) - _HIT_CHARS))
    end = start + _HIT_CHARS
    return ("…" if start else "") + shown[start:end] + ("…" if end < len(shown) else "")


def _search_reply(
    labels: dict[int, str],
    searched: list[tuple[int, str]],
    needle: str,
    first_line: int,
) -> list[str]:
    """Build the reply lines of a search over these numbered lines.

    Returns:
        The count, one line per hit from first_line on, and the note on a cut.
    """
    hits = [
        (number, f"{labels.get(number, 'workbook')}, line {number}: {shown}")
        for number, line in searched
        if labels.get(number) != "thumbnails"
        and (shown := _hit(line, needle)) is not None
    ]
    if not hits:
        return [f"No matches for '{needle}'."]
    total = f"{len(hits)} {'match' if len(hits) == 1 else 'matches'} for '{needle}'"
    rest = [(number, text) for number, text in hits if number >= first_line]
    if not rest:
        return [f"{total}, none from line {first_line} on."]
    kept = _cut([text for _, text in rest])
    reply = [f"{total}:"] + [text for _, text in rest[:kept]]
    if kept < len(rest):
        reply.append(
            f"{kept} of {len(hits)} matches shown; "
            f"continue with first_line={rest[kept][0]}"
        )
    return reply


def _part_reply(numbered: list[tuple[int, str]], first_line: int | None) -> list[str]:
    """Build the reply lines that show a part's numbered lines.

    Returns:
        The lines from first_line on, with notes on over-long lines and the cut.

    Raises:
        ToolFailure: If first_line is past the part's end.
    """
    entries = [(n, text) for n, text in numbered if n >= (first_line or 1)]
    if not entries:
        raise ToolFailure(
            f"No line from {first_line} on: the part's last line is {numbered[-1][0]}."
        )
    kept = entries[: _cut([text for _, text in entries])]

    reply: list[str] = []
    if long := [n for n, text in kept if len(text) > _LINE_LIMIT]:
        reply.append(_long_line_note(long))
    reply += [text for _, text in kept]
    if len(kept) < len(entries):
        reply.append(
            f"lines {kept[0][0]}-{kept[-1][0]} of {numbered[-1][0]} shown; "
            f"continue with first_line={entries[len(kept)][0]}"
        )
    return reply


@mcp.tool(
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True),
)
async def read_xml(params: ReadXmlInput) -> str:
    """Show or search the XML of a .twb or .twbx, written in Tableau's style.

    Use it only if the other tools don't show what is needed. To show, name exactly
    one of worksheet_name, dashboard_name, data_source_name or part. search finds
    plain text, ignoring case, in the whole workbook or in the one part named: one
    hit per line, no regular expressions, thumbnails skipped. Secrets are hidden. A
    long result is cut; first_line continues it.

    Returns:
        The XML lines or the search hits, with notes on unsaved edits, over-long
        lines and the cut.

    Raises:
        ToolFailure: If two parts are named, neither a part nor search is given, the
            workbook has no such part, or first_line is past the shown part's end.
    """
    named = sum(bool(getattr(params, name)) for name in _PART_INPUTS)
    if named > 1 or not (named or params.search):
        raise ToolFailure(
            f"Give exactly one of {', '.join(_PART_INPUTS)}, or search, "
            "alone or with one of them."
        )
    tree = _parse_workbook(params.file_path)
    shown = indent_copy(tree)
    root = shown.getroot()
    _hide(root)
    lines, spans = numbered_text(shown)
    numbers = (
        [
            number
            for element in _find_part(root, params)
            for number in range(spans[element][0], spans[element][1] + 1)
        ]
        if named
        else range(1, len(lines) + 1)
    )
    numbered = [(n, lines[n - 1]) for n in numbers]

    reply: list[str] = []
    if _tree_hash(tree) != context.disk_state[_check_path(params.file_path)][1]:
        reply.append("Includes unsaved edits.")
    if params.search:
        reply += _search_reply(
            _part_labels(root, spans), numbered, params.search, params.first_line or 1
        )
    else:
        reply += _part_reply(numbered, params.first_line)
    return "\n".join(reply)
