"""The reply of a changing tool: one line of full sentences.

Plain text helpers: the module imports nothing from the package.
"""

# Ends a "field not found" error, so the caller knows where to look the name up
_FIELD_NAMES_HINT = "list_fields shows the names."


def _count(n: int, noun: str) -> str:
    """Write a count with its noun, plural from 2 on.

    Returns:
        ``""`` for 0, ``"1 <noun>"`` for 1, ``"<n> <noun>s"`` otherwise.
    """
    if n == 0:
        return ""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _also(label: str, items: list[str]) -> str:
    """Name the side effects of a change in one sentence.

    Empty items are left out.

    Returns:
        ``"Also <label>: <items>."``; ``""`` without a non-empty item.
    """
    shown = [item for item in items if item]
    return f"Also {label}: {', '.join(shown)}." if shown else ""


def _mark_note(given: str, written: str, of: str = "") -> str:
    """Name the mark class written for a mark type when the names differ.

    The tools refuse the written name as input, so the note shows both. ``of`` names
    the input the mark type belongs to, for a tool that takes several.

    Returns:
        ``"Mark type: <given> (written as <written>)."``, with ``"Mark type of <of>:"``
        when ``of`` is given, when the names differ by more than spaces and case;
        ``""`` otherwise.
    """
    same = given.replace(" ", "").casefold() == written.replace(" ", "").casefold()
    label = f"Mark type of {of}" if of else "Mark type"
    return "" if same else f"{label}: {given.strip()} (written as {written})."


def _reply(head: str, *notes: str) -> str:
    """Build the reply of a changing tool from its head sentence and notes.

    Each part is a full sentence; empty parts are left out.

    Returns:
        The non-empty parts joined with one space.
    """
    return " ".join(part for part in (head, *notes) if part)
