"""Read a CSV file and build a new workbook package from it."""

import csv
import io
import re
from datetime import date
from pathlib import Path

from mcp_coder_utils.tool_wrapper import ToolFailure

_SEPARATORS = (",", ";", "\t", "|")
# ASCII digits only, so values written with other digits stay text.
_REAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# A value of digits and number or date punctuation that fits neither pattern above.
_NUMBER_OR_DATE_LIKE = re.compile(r"[0-9\s.,:/'+\-]*[0-9][0-9\s.,:/'+\-]*")


def _separator(text: str) -> str:
    """Return the separator that splits the first record into the most fields.

    The record is parsed as CSV, so a separator inside quotes doesn't count. On a tie or a
    single column, the comma.
    """
    counts = {
        sep: len(next(csv.reader(io.StringIO(text, newline=""), delimiter=sep), []))
        for sep in _SEPARATORS
    }
    most = max(counts.values())
    best = [sep for sep, count in counts.items() if count == most]
    return best[0] if most > 1 and len(best) == 1 else ","


def _read_csv(given: str, data: bytes) -> tuple[str, list[str], list[list[str]]]:
    """Decode and parse a CSV file's bytes into its separator, header and data rows.

    `given` is the path as the caller wrote it; every refusal names it.

    Returns:
        The separator, the header row and the data rows.

    Raises:
        ToolFailure: If the bytes are not UTF-8 or not readable as CSV, or the header row
            is missing or has an empty or duplicate name (ignoring letter case).
    """
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ToolFailure(
            f"'{given}' is not UTF-8: save the CSV file as UTF-8 and try again"
        ) from None
    try:
        separator = _separator(text)
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=separator))
    except csv.Error as exc:
        raise ToolFailure(f"Could not read '{given}' as CSV: {exc}") from None
    if not rows or not rows[0]:
        raise ToolFailure(
            f"'{given}' has no header row: the first row must hold the column names"
        )
    header = rows[0]
    seen: dict[str, str] = {}
    for number, name in enumerate(header, start=1):
        if not name.strip():
            raise ToolFailure(
                f"'{given}' has an empty column name in column {number}: "
                "every column of the first row needs a name"
            )
        # Field lookups fall back to ignoring letter case, so such names would clash.
        key = name.lower()
        if key in seen:
            raise ToolFailure(
                f"'{given}' has the duplicate column names '{seen[key]}' and "
                f"'{name}': column names must be unique, ignoring letter case"
            )
        seen[key] = name
    return separator, header, rows[1:]


def _is_date(value: str) -> bool:
    """Return whether a `YYYY-MM-DD` value is a real calendar date."""
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _column_types(
    header: list[str], rows: list[list[str]]
) -> tuple[list[str], list[str]]:
    """Return one datatype per column and the columns whose format isn't recognised.

    A column is `date` or `real` only if every non-empty value fits; otherwise `string`.
    A missing cell of a short row counts as empty; extra cells are ignored. A text column
    is named as unrecognised when all its values look like numbers or dates.
    """
    types: list[str] = []
    unrecognised: list[str] = []
    for i, name in enumerate(header):
        values = [row[i] if i < len(row) else "" for row in rows]
        filled = [v for v in values if v.strip()]
        if filled and all(_DATE.fullmatch(v) and _is_date(v) for v in filled):
            types.append("date")
        elif filled and all(_REAL.fullmatch(v) for v in filled):
            types.append("real")
        else:
            types.append("string")
            if filled and all(_NUMBER_OR_DATE_LIKE.fullmatch(v) for v in filled):
                unrecognised.append(name)
    return types, unrecognised


def _package_name(csv_path: str) -> str:
    """Return the CSV file's name inside the package.

    Every character of the stem except letters, digits, space, `_` and `-` becomes `_`.
    """
    stem = Path(csv_path).stem
    safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in stem)
    return f"{safe}.csv"
