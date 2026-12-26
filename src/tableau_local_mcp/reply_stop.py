"""The shared stopping point of the reading tools, and the helpers of their replies.

A reply ends after a complete entry, before it passes ``STOP_CHARS`` or
``STOP_LINES``, and says ``N of M shown``. Both limits sit below the server's
hard reply limits (24,000 characters, 1,000 lines), so that cut stays a safety
net. ``LINE_CHARS`` is the wrap width of name and value lists, below the hard
limit of 4,000 characters per line.
"""

from collections.abc import Sequence

STOP_CHARS = 20_000
STOP_LINES = 900
LINE_CHARS = 1_000


def _quoted(name: str) -> str:
    """Quote a name that holds a comma, so a comma-separated list stays readable.

    Returns:
        ``"name"`` when the name holds a comma, else the name as it is.
    """
    return f'"{name}"' if "," in name else name


def _bare(text: str) -> str:
    """Remove brackets and letter case, for the name match.

    Returns:
        The text without brackets, case-folded.
    """
    return text.replace("[", "").replace("]", "").casefold()


def _matches(needle: str, *names: str) -> bool:
    """Tell whether ``needle`` is part of one of ``names``.

    The match ignores letter case and brackets on both sides, so ``sales``
    finds ``[Sales Band]``.

    Returns:
        True when one of the names holds the needle.
    """
    bare = _bare(needle)
    return any(bare in _bare(name) for name in names)


def _wrap(label: str, items: Sequence[str], count: int | None = None) -> list[str]:
    """Write ``label (N): a, b, …`` over lines of at most ``LINE_CHARS``.

    A continuation line is indented two spaces; a line only passes
    ``LINE_CHARS`` when one item alone is longer. Every item goes through
    ``_quoted``.

    Args:
        label: The text before the count.
        items: The names or values to list.
        count: The count to show; defaults to the number of items, a cut list
            passes its full size.

    Returns:
        The lines, without newlines.
    """
    lines: list[str] = []
    line = f"{label} ({len(items) if count is None else count}):"
    first = True
    for item in items:
        piece = _quoted(item)
        if first:
            line = f"{line} {piece}"
            first = False
        # The trailing 1 keeps room for the comma a broken line ends with.
        elif len(line) + 2 + len(piece) + 1 <= LINE_CHARS:
            line = f"{line}, {piece}"
        else:
            lines.append(f"{line},")
            line = f"  {piece}"
    lines.append(line)
    return lines


def _stop_line(shown: int, total: int, hint: str = "") -> str:
    """Write the closing line of a cut reply.

    Returns:
        ``N of M shown``, with ``, filter by <hint>`` when a hint is given.
    """
    text = f"{shown} of {total} shown"
    return f"{text}, filter by {hint}" if hint else text


def _fits(text: str) -> bool:
    """Tell whether a reply stays within the stopping point.

    Returns:
        True when the text is within ``STOP_CHARS`` and ``STOP_LINES``.
    """
    return len(text) <= STOP_CHARS and text.count("\n") + 1 <= STOP_LINES


def _fit(
    entries: Sequence[str], *, head: str = "", sep: str = "\n", hint: str = ""
) -> str:
    """Join complete entries until the next one would pass the stopping point.

    The first entry is always shown whole. When entries are left out, the
    reply ends with ``_stop_line``, joined with ``sep`` as the entries are.

    Args:
        entries: The formatted entries, in reply order.
        head: An optional first part, before the entries.
        sep: The text between head, entries and closing line.
        hint: The parameter that narrows the reply, named in the closing line.

    Returns:
        The reply, without a trailing newline.
    """
    parts = ([head] if head else []) + list(entries)
    text = sep.join(parts)
    if _fits(text):
        return text
    sep_lines = sep.count("\n")
    # Room for the closing line, measured at its longest count.
    reserve_chars = len(sep) + len(_stop_line(len(entries), len(entries), hint))
    chars = len(head)
    newlines = head.count("\n")
    started = bool(head)
    kept: list[str] = []
    for entry in entries:
        add_chars = len(entry) + (len(sep) if started else 0)
        add_lines = entry.count("\n") + (sep_lines if started else 0)
        too_long = chars + add_chars + reserve_chars > STOP_CHARS
        too_many = newlines + add_lines + sep_lines + 1 > STOP_LINES
        if kept and (too_long or too_many):
            break
        kept.append(entry)
        chars += add_chars
        newlines += add_lines
        started = True
    if len(kept) == len(entries):
        return text
    stop = _stop_line(len(kept), len(entries), hint)
    return sep.join(([head] if head else []) + kept + [stop])


def _fit_groups(
    groups: Sequence[tuple[str, Sequence[str]]], *, head: str = "", hint: str = ""
) -> str:
    """Write grouped name lists, cut after a complete name at the stopping point.

    When everything fits, the groups keep their order. Otherwise the smallest
    group comes first, names are added while they fit (the first one always),
    each started group shows its full count, and the reply ends with
    ``_stop_line`` counting names.

    Args:
        groups: ``(label, names)`` pairs, in reply order.
        head: An optional first line, before the groups.
        hint: The parameter that narrows the reply, named in the closing line.

    Returns:
        The reply, without a trailing newline.
    """
    full = ([head] if head else []) + [
        line for label, items in groups for line in _wrap(label, items)
    ]
    text = "\n".join(full)
    total = sum(len(items) for _, items in groups)
    if _fits(text) or total <= 1:
        return text
    ordered = sorted(groups, key=lambda group: len(group[1]))

    def render(shown: int) -> str:
        lines = [head] if head else []
        left = shown
        for label, items in ordered:
            if left <= 0:
                break
            part = items[:left]
            lines += _wrap(label, part, count=len(items))
            left -= len(part)
        lines.append(_stop_line(shown, total, hint))
        return "\n".join(lines)

    # Every shown name takes at least ", ", so no more than half the limit fit.
    low, high = 1, min(total - 1, STOP_CHARS // 2)
    while low < high:
        mid = (low + high + 1) // 2
        if _fits(render(mid)):
            low = mid
        else:
            high = mid - 1
    return render(low)
