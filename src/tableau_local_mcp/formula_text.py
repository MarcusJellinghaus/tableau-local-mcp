"""Formula text only: split a formula into code, strings, comments and references; escape names.

This module imports nothing from the package, so every other module can use it.
"""

import re
from dataclasses import dataclass

from mcp_coder_utils.tool_wrapper import ToolFailure

# A bracketed name; ]] stands for ]. The possessive quantifier never gives back a ]],
# so "[Size [cm]]" has no closing bracket instead of ending after "[cm]".
_NAME = r"\[(?:[^\]]|\]\])*+\]"
_CHAIN = rf"{_NAME}(?:\.{_NAME})*+"
_CHAIN_RE = re.compile(_CHAIN)
_NAME_RE = re.compile(_NAME)
# A trailing ":<digits>" after the suffix, e.g. the ":2" of "sum:Amount:qk:2".
_NUMBER_RE = re.compile(r"(.*)(:\d+)", re.DOTALL)

# One pass finds strings, comments and references; "bad" catches a quote, bracket or
# comment start that begins none of them.
_TOKEN_RE = re.compile(
    r"""
    (?P<string>'(?:[^']|'')*+'|"(?:[^"]|"")*+")
    |(?P<comment>//[^\r\n]*|/\*.*?\*/)
    |(?P<ref>"""
    + _CHAIN
    + r""")
    |(?P<bad>['"\[\]]|/\*)
    """,
    re.VERBOSE | re.DOTALL,
)

_BRACKET_HINT = "A ] inside a name is written ]], e.g. [Size [cm]]]."


def _bad_token_message(text: str, position: int) -> str:
    """Describe a quote, bracket or comment start that begins nothing valid.

    Returns:
        The error text naming the problem and its 1-based position.
    """
    where = f"at position {position} of the formula."
    if text == "[":
        return f"Unclosed bracket {where} {_BRACKET_HINT}"
    if text == "]":
        return f"Bracket ] without [ {where} {_BRACKET_HINT}"
    if text == "/*":
        return f"Unclosed comment {where}"
    return f"Unclosed quote {where}"


def _split_formula(formula: str) -> list[tuple[str, str]]:
    """Cut a formula into (kind, text) pieces; kind is "code", "string", "comment" or "ref".

    Joining the texts gives the formula back unchanged, line breaks included. A "ref" is
    one reference chain such as ``[Amount]`` or ``[ds].[Amount]``, as written.

    Returns:
        The pieces in formula order; no empty "code" pieces.

    Raises:
        ToolFailure: For an unclosed bracket, quote or comment, or a ] without [.
    """
    pieces: list[tuple[str, str]] = []
    end = 0
    for match in _TOKEN_RE.finditer(formula):
        kind = match.lastgroup or "code"
        if kind == "bad":
            raise ToolFailure(_bad_token_message(match.group(), match.start() + 1))
        if match.start() > end:
            pieces.append(("code", formula[end : match.start()]))
        pieces.append((kind, match.group()))
        end = match.end()
    if end < len(formula):
        pieces.append(("code", formula[end:]))
    return pieces


def _chain_names(ref: str) -> list[str]:
    """Return the bracketed names of a reference chain.

    Returns:
        ``[a].[b]`` as ``["[a]", "[b]"]``.
    """
    return _NAME_RE.findall(ref)


def _is_name_chain(text: str) -> bool:
    """Tell whether text is exactly one valid reference chain.

    Returns:
        True for ``[a]`` or ``[a].[b]``; False for ``[Top [x]]`` (unmatched brackets).
    """
    return _CHAIN_RE.fullmatch(text) is not None


def _escape_name(name: str) -> str:
    """Put brackets around a name and double every ``]`` in it.

    Returns:
        ``Size [cm]`` as ``[Size [cm]]]``.
    """
    return "[" + name.replace("]", "]]") + "]"


def _unbracket(name: str) -> str:
    """Remove one outer bracket pair from a column name and unescape its ``]]``.

    Returns:
        ``[Size [cm]]]`` as ``Size [cm]``; a name without outer brackets unchanged.
    """
    if len(name) >= 2 and name[0] == "[" and name[-1] == "]":
        return name[1:-1].replace("]]", "]")
    return name


def _split_chain(text: str) -> tuple[str, str] | None:
    """Split a reference chain after its first name.

    Returns:
        ``[a].[b].[c]`` as ``("[a]", "[b].[c]")``; None for a single name or text that is
        not a valid chain.
    """
    if not _is_name_chain(text):
        return None
    names = _chain_names(text)
    if len(names) < 2:
        return None
    return names[0], ".".join(names[1:])


def _short_ref(ref: str) -> str:
    """Write a qualified column-instance ref without datasource and brackets.

    Returns:
        ``[federated.sales].[sum:Amount:qk]`` as ``sum:Amount:qk``; a ref that is no
        chain of two names without its outer brackets.
    """
    split = _split_chain(ref)
    return _unbracket(split[1] if split is not None else ref)


@dataclass(frozen=True)
class _Qualifier:
    """One reading of ``prefix:name:suffix``."""

    prefixes: tuple[str, ...]  # outermost first: ("pcto", "sum")
    name: str  # plain text, or a bracketed chain for a chain input
    suffix: str  # "qk", "nk", "ok"
    number: str  # ":2" or ""


def _qualifier_readings(text: str) -> list[_Qualifier]:
    """Read text as ``prefix:name:suffix`` in every way its colons allow.

    A one-name chain loses its brackets first, so ``[sum:Amount:qk]`` reads like
    ``sum:Amount:qk``; for a longer chain the qualifier sits in the last name. A trailing
    ``:<digits>`` is cut off as the number. The first reading has one prefix and keeps
    every inner colon in the name; each further reading moves one more leading part of the
    name into the prefixes, for table-calc forms such as ``pcto:sum:Amount:qk``.

    Returns:
        The readings in that order; none for text with fewer than two colons.
    """
    names = _chain_names(text) if _is_name_chain(text) else []
    head, body = (names[:-1], _unbracket(names[-1])) if names else ([], text)
    number = ""
    number_match = _NUMBER_RE.fullmatch(body)
    if number_match:
        body, number = number_match.group(1), number_match.group(2)
    first, last = body.find(":"), body.rfind(":")
    if first == last:
        return []
    prefixes: tuple[str, ...] = (body[:first],)
    name, suffix = body[first + 1 : last], body[last + 1 :]
    readings: list[_Qualifier] = []
    while True:
        if all(prefixes) and name and suffix:
            full_name = ".".join([*head, _escape_name(name)]) if head else name
            readings.append(_Qualifier(prefixes, full_name, suffix, number))
        if ":" not in name:
            return readings
        prefix, name = name.split(":", 1)
        prefixes = (*prefixes, prefix)
