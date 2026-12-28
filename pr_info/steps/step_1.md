# Step 1: `_inner_name` and the duplicate check on inner names

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of
issue #230: add `_inner_name` to `csv_workbook.py` and make `_read_csv` refuse headers
whose inner names are equal, ignoring case. Tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/csv_workbook.py`
- `tests/test_csv_workbook.py`

## WHAT

```python
# Tableau's inner name of a CSV header: brackets become parentheses, and each line-break
# or tab character becomes `_`.
_INNER_NAME = str.maketrans({"[": "(", "]": ")", "\r": "_", "\n": "_", "\t": "_"})


def _inner_name(header: str) -> str:
    """Return the name Tableau gives a CSV header inside the workbook and the extract."""
    return header.translate(_INNER_NAME)
```

The docstring says what the function does and why (Tableau asks the workbook and the
extract for this name), without examples: the comment above `_INNER_NAME` holds the
mapping.

## HOW

In `_read_csv`, the loop over the header uses `key = _inner_name(name).lower()` instead of
`name.lower()`. Update the comment above it: Tableau's inner names must differ too, and
field lookups ignore letter case. The refusal message stays as it is. Update the
`Raises:` line of the docstring: duplicate inner names, ignoring letter case.

## ALGORITHM

```
seen = {}
for number, name in enumerate(header, 1):
    check name
    key = _inner_name(name).lower()
    if key in seen: refuse naming seen[key] and name
    seen[key] = name
```

## DATA

`_read_csv` still returns `(separator, header, rows)`, with the header as written.

## TESTS

`tests/test_csv_workbook.py`:

- New, parametrized `test_names_equal_inside_tableau_are_refused`. Each case is a CSV
  whose first row holds two names that differ as written but have the same inner name:
  - `Size [cm]` and `size (CM)`
  - `"a\tb"` and `a_b` (quoted so the tab can't be the separator)
  - `"a\r\nb"` and `a__b`

  Expect a `ToolFailure` containing
  `"'a.csv' has the duplicate column names '<first>' and '<second>'"`, with both names as
  written.
- `test_duplicate_header_names_are_refused_ignoring_case` and
  `test_special_names_are_kept_as_given` stay unchanged and must still pass.

Slow or integration tests: none.
