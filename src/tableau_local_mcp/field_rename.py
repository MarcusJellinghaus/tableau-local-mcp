"""The caption of a field where Tableau stores it outside the field itself.

URL actions name fields by caption in placeholders of their link, e.g. ``<Region>``,
``<[Region]>`` or ``<ATTR(Region)>``, as written or percent-encoded.
"""

import re
from urllib.parse import unquote

from tableau_local_mcp.formula_text import _unbracket

# The delimiters of a placeholder, plain or percent-encoded (hex in any case)
_LT, _GT = "(?:<|%3[Cc])", "(?:>|%3[Ee])"
_LB, _RB = r"(?:\[|%5[Bb])", r"(?:\]|%5[Dd])"
_LP, _RP = r"(?:\(|%28)", r"(?:\)|%29)"

# Any field name a placeholder can hold
_ANY_NAME = r"[^<>\[\]]+?"


def _placeholder_re(name: str) -> re.Pattern[str]:
    """Return the pattern of a URL action placeholder whose field matches ``name``.

    ``name`` is a regex fragment: the escaped caption for a rename, "any name" for the
    scan. Matches ``<X>``, ``<[X]>``, ``<FUNC(X)>``, ``<FUNC([X])>``, each with its
    delimiters plain or percent-encoded. An optional ``)`` before ``>`` is accepted
    without its ``(``; such a match yields a name that names no field.

    Returns:
        The compiled pattern; groups ``name`` (the field) and ``inner`` (everything
        between ``<`` and ``>``).
    """
    inner = rf"(?P<inner>(?:\w+{_LP})?{_LB}?(?P<name>{name}){_RB}?{_RP}?)"
    return re.compile(_LT + inner + _GT)


_ANY_PLACEHOLDER_RE = _placeholder_re(_ANY_NAME)


def _link_captions(text: str) -> list[str]:
    """Return the field names the placeholders of a URL action link name.

    ``text`` is read as written and percent-decoded. Per placeholder its field name and
    its whole inner text count, each with one outer bracket pair removed, so a caption
    such as ``Sales (EUR)`` is found as a whole and ``ATTR(Region)`` as ``Region``.

    Returns:
        Each name once, in order.
    """
    found = [
        _unbracket(part)
        for form in dict.fromkeys((text, unquote(text)))
        for match in _ANY_PLACEHOLDER_RE.finditer(form)
        for part in (match["name"], match["inner"])
    ]
    return list(dict.fromkeys(found))
