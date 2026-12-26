"""Formula text only: split a formula into code, strings, comments and references; escape names.

This module imports nothing from the package, so every other module can use it.
"""

import re

from mcp_coder_utils.tool_wrapper import ToolFailure

# A bracketed name; ]] stands for ]. The possessive quantifier never gives back a ]],
# so "[Size [cm]]" has no closing bracket instead of ending after "[cm]".
_NAME = r"\[(?:[^\]]|\]\])*+\]"
_CHAIN = rf"{_NAME}(?:\.{_NAME})*+"
_CHAIN_RE = re.compile(_CHAIN)
_NAME_RE = re.compile(_NAME)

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
