"""The case type and the check of the one-field-per-place tests of the field use search."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.workbook_io import _parse_workbook


@dataclass(frozen=True)
class _Place:
    """One field in one place of a workbook built from BASE_TWB."""

    id: str
    edit: Callable[[str], str]  # changes BASE_TWB text with _replace_once
    field: tuple[str, str]  # (datasource name, stored name) searched
    expected: tuple[str, str, str, str]  # (role, kind, name, place)


def _in_sheet_1(old: str, new: str) -> Callable[[str], str]:
    """Return an edit that replaces ``old`` once inside worksheet "Sheet 1".

    BASE_TWB's two worksheets share most of their text, so the edit is limited to the
    part before "Sheet 2".
    """

    def edit(text: str) -> str:
        sheet_1, sep, rest = text.partition("<worksheet name='Sheet 2'>")
        return _replace_once(sheet_1, old, new) + sep + rest

    return edit


def _edits(*edits: Callable[[str], str]) -> Callable[[str], str]:
    """Return an edit that applies ``edits`` in order."""

    def edit(text: str) -> str:
        for one in edits:
            text = one(text)
        return text

    return edit


def _check_place(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    case: _Place,
) -> None:
    """Assert that the case's workbook is valid and its field is found in its place."""
    path = write_twb(case.edit(BASE_TWB))
    root = _parse_workbook(str(path)).getroot()
    assert schema_errors(path) == []
    ds_name, name = case.field
    ds = root.find(f"./datasources/datasource[@name='{ds_name}']")
    assert ds is not None, ds_name
    elem = next(f.elem for f in _all_fields(ds) if f.name == name)
    uses = [(u.role, u.kind, u.name, u.place) for u in _find_uses(root, ds, elem)]
    assert case.expected in uses, uses
