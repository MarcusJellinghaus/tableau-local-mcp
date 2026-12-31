"""Compare the findings of a file and its unsaved tree, and write them as a reply."""

from collections import Counter
from collections.abc import Iterable

from .findings import Finding, problems

# Kind of finding -> the tool that repairs it. A kind without a tool has no entry, so
# it gets no hint (a zone with an unknown sheet, a sheet without a window).
HINTS: dict[str, str] = {
    "formula": "tableau_modify_calculated_field",
    "shelf": "tableau_modify_shelves",
    "filter": "tableau_remove_worksheet_filter with field_name",
    "encoding": "tableau_remove_encoding",
    "action": "tableau_remove_action",
    "manifest": "tableau_add_sort on the same field",
    "date-filter": "tableau_add_relative_date_filter on the same field",
    "heatmap": "tableau_modify_worksheet with mark_type Density on a Density sheet",
    "dashboard-size": "tableau_modify_dashboard",
    "sort": "tableau_remove_sort with field_name",
    "datasource-filter": "tableau_remove_datasource_filter with field_name",
    "hidden-field": "tableau_set_field_properties with hidden=false",
    "tooltip-dimension": (
        "tableau_add_encoding with encoding_type='tooltip' on the same field"
    ),
    "tooltip-unsupported": (
        "tableau_remove_encoding with encoding_type='tooltip'; this clears the whole"
        " Tooltip shelf"
    ),
}

CLEAN = "No problems found. That doesn't prove that Tableau opens the file."


def _with_hint(text: str, kind: str) -> str:
    """Return text, followed by the repair hint of the kind when it has one."""
    hint = HINTS.get(kind)
    return f"{text} → {hint}" if hint else text


def line(finding: Finding) -> str:
    """Return the owner and message of a finding, with its repair hint if it has one."""
    return _with_hint(finding.text, finding.kind)


def compare(
    disk: list[Finding], memory: list[Finding]
) -> tuple[list[Finding], list[Finding]]:
    """Split the findings of the tree in memory into new ones and those already on disk.

    Findings compare by key and are counted, so two equal findings are two. A finding
    only on disk was fixed by the edits and is in neither list.

    Returns:
        (new, old), both from memory and in its order.
    """
    left = Counter(finding.key for finding in disk)
    new: list[Finding] = []
    old: list[Finding] = []
    for finding in memory:
        if left[finding.key]:
            left[finding.key] -= 1
            old.append(finding)
        else:
            new.append(finding)
    return new, old


def group_lines(findings: list[Finding]) -> list[str]:
    """Return one line per (kind, message): the message, its owners and the hint.

    An owner that has the finding more than once is followed by ×n. Lines are in the
    order of each group's first finding, owners in the order they were found.

    Returns:
        The lines, e.g. "[x] is used but not declared (worksheet 'A', worksheet 'B')".
    """
    owners: dict[tuple[str, str], Counter[str]] = {}
    for finding in findings:
        owners.setdefault((finding.kind, finding.message), Counter())[
            finding.owner
        ] += 1
    lines = []
    for (kind, message), counts in owners.items():
        named = ", ".join(
            owner if count == 1 else f"{owner} ×{count}"
            for owner, count in counts.items()
        )
        lines.append(_with_hint(f"{message} ({named})", kind))
    return lines


def _count(n: int, word: str) -> str:
    """Return "1 problem" or "2 problems"."""
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _section(heading: str, findings: Iterable[Finding]) -> list[str]:
    """Return the heading and the grouped lines; nothing when there are no findings."""
    lines = group_lines(list(findings))
    return [heading, *(f"- {text}" for text in lines)] if lines else []


def report(old: list[Finding], new: list[Finding] | None = None, note: str = "") -> str:
    """Write the reply of a check.

    Args:
        old: The findings already in the file on disk; all findings when new is None.
        new: The findings only the unsaved edits brought, or None for a check of the
            file alone.
        note: A last line, e.g. why the unsaved edits weren't compared; "" for none.

    Returns:
        The head with the counts (or the clean text), the problems from the unsaved
        edits, those already on disk, the warnings, then the note.
    """
    found = [*(new or []), *old]
    warnings = [finding for finding in found if finding.severity == "warning"]
    n_problems = len(problems(found))
    if n_problems == 0:
        lines = [CLEAN]
    else:
        lines = [
            f"{_count(n_problems, 'problem')}, {_count(len(warnings), 'warning')}."
        ]
        if new is None:
            lines += _section("Problems:", problems(old))
        else:
            lines += _section("From the unsaved edits:", problems(new))
            lines += _section("Already in the file on disk:", problems(old))
    lines += _section("Warnings:", warnings)
    if note:
        lines.append(note)
    return "\n".join(lines)
