# Step 14 (D4): empty values refused

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 6 ("Other tools with
the same gap", rows `apply_theme` `worksheet_names: []`, `set_tooltip`,
`modify_parameter`, `set_axis`, `set_legend`) and this file. Implement step 14 only:
tests first, then the code, then make every check pass. One commit.

Input names stay until step 19 (`legend_type` → `mark_property` there).

## WHERE

- `tools/themes.py`, `tools/tooltips.py`, `tools/parameters.py`, `tools/formatting.py`
  (`tableau_set_axis`), `tools/encodings.py` (`tableau_set_legend`)

## WHAT

| Tool | Change |
|---|---|
| `apply_theme` | `worksheet_names: []` refused; left out still means all sheets |
| `set_tooltip` | an empty field list refused |
| `modify_parameter` | an empty value list for a list parameter refused |
| `set_axis` | `field_name: ""` (or spaces) refused; left out still means all axes |
| `set_legend` | `legend_type` required (no default colour) |

## ALGORITHM

Each a check before any change, with a message naming the input and what to give instead.

## DATA

Refusals only; successful replies unchanged.

## TESTS

- Add to `tests/tools/test_left_out_inputs.py`: one refusal per row; the left-out forms
  still work (`apply_theme` without `worksheet_names`, `set_axis` without `field_name`).
- Change existing calls of `tableau_set_legend` without `legend_type` in
  `tests/tools/test_encoding_legends.py`, `test_sheet_settings.py` and schema cases.
- Slow/integration: none.
