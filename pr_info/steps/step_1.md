# Step 1: Filter single rows (`apply_to` on `tableau_add_worksheet_filter`)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then issue #216 (section "1. Filter single
rows"). Implement this step only, test first: write the tests, see them fail, then
implement. Finish with all project checks passing and one commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py`
- New test file `tests/tools/test_filter_rows.py` (`tests/tools/test_filters_worksheet.py` is
  nearly full)
- `tests/schema_cases/cases_filters.py`, `tests/schema_cases/reply_cases_filters.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`, `tests/description_snapshot.json`
- `README.md` (line of `tableau_add_worksheet_filter`), `tests/LLM_TEST_PLAN.md` (FILT-02),
  `docs/architecture/architecture.md` only if a sentence there describes the filter reply

## WHAT

- `AddWorksheetFilterInput.apply_to: str = Field(default="total", description=…)`. Short
  description, about 150 characters, e.g. "For quantitative filters on a measure: 'total' filters
  the total per mark, 'rows' filters single rows (e.g. single orders) before they are added
  up."
- `_check_unused_inputs(params)`: also checks `apply_to` (lower case): unknown value →
  `ToolFailure("Unknown apply_to '<x>'. Use 'total' or 'rows'.")`; `rows` with
  `filter_type='categorical'` → `"apply_to 'rows' is not used by categorical filters; omit it."`
- New helper in the same module:

  ```python
  def _row_info(info: dict[str, Any], ds_name: str, field_name: str) -> dict[str, Any]:
      """Return the info of a filter on single rows: the measure as [none:<field>:qk]."""
  ```

- New helper for the reply:

  ```python
  def _kind_notes(view: etree._Element, info: dict[str, Any], ds_name: str) -> list[str]:
      """Say what a quantitative filter on a measure filters, and name the other kind that stays."""
  ```

## HOW

In `tableau_add_worksheet_filter`, after `_resolve_sheet_field` and before the filter is built:
`if apply_to == "rows": info = _row_info(info, ds_name, params.field_name)`. `ds_name` is
`ds_elem.get("name")`. After `_insert_after_last`, for `filter_type == "quantitative"`, add
`*_kind_notes(view, info, ds_name)` to the `_reply` call, after the dependency notes. Nothing else in the
tool changes. Replacing works as before: `_same_field` keeps `none:` and `sum:` apart, so a
total filter and a row filter on one field both stay.

## ALGORITHM

`_row_info`:

```
col = info["column_elem"]
if info["explicit"]: refuse "apply_to 'rows' takes the plain field name; '<field>' has a prefix.
    none:<caption>:qk alone already filters single rows."
if col.tag != "column" or col.get("role") != "measure": return info   # dimension, group, set, date: no effect
if _is_aggregated(col): refuse "'<label>' is already aggregated, so it can't filter single rows."
if col.get("datatype") not in ("real", "integer"): refuse "'<label>' is not a number, so it can't filter single rows."
return _field_info(col, ds_name, ("none",), "qk")
```

`_kind_notes`:

```
col = info["column_elem"]; if col.tag != "column" or role != "measure": return []
rows = info["base_prefix"] == "none"
text = "It filters single rows." if rows else "It filters the total per mark."
if _is_aggregated(col): return [text]   # _field_info corrects none to usr: no row form exists
other = _field_info(col, ds_name) if rows else _field_info(col, ds_name, ("none",), "qk")
if other["qualified_ref"] == info["qualified_ref"]: return [text]   # never name the new filter itself
if a view filter has column == other["qualified_ref"]: add f"The filter {_short_ref(other ref)} on <the total | single rows> stays."
return [text, maybe that sentence]
```

`_is_aggregated` and `_field_info` come from `field_lookup` (already imported partly).

## DATA

Reply examples (one line through `_reply`):

- `Added filter none:Amount:qk on 'Sheet 1'. It filters single rows.`
- `Added filter sum:Amount:qk on 'Sheet 1'. It filters the total per mark. The filter none:Amount:qk on single rows stays.`
- A categorical filter or a filter on a dimension or date: no new sentence.

## TESTS

`tests/tools/test_filter_rows.py`, one test per decision, checking the XML in the cached
tree or the reply:

- `rows` on Amount writes `filter[@column='[ds].[none:Amount:qk]']` with a `none` column
  instance; the reply says "It filters single rows."
- default (`total`) writes `sum:Amount:qk`; the reply says "It filters the total per mark."
- `field_name="none:Amount:qk"` without `apply_to` → the row form and "single rows".
- `rows` refused: aggregated calculation ("is already aggregated"), table calculation,
  categorical filter ("not used by categorical filters"), string measure ("not a number"),
  `sum:Amount:qk`, `none:Amount:qk` (typed prefix); unknown `apply_to` value. Each refusal
  leaves the workbook unchanged.
- `rows` on a date dimension (Order Date, quantitative, mode min) → the same reference as
  without `apply_to`, no kind sentence.
- `rows` on a non-date dimension or a group (quantitative filter) → the same reference as
  without `apply_to`, no kind sentence.
- a total (default) quantitative filter on an aggregated calculation → the reply contains
  "It filters the total per mark." and no "stays" sentence.
- a row filter added after a total filter on Amount: both filters in the view, the reply names
  the total filter; and the other way round.
- a per-row calculated measure with `rows` → `none:` reference, no prefix note.

Schema cases: one `Case` in `cases_filters.py` for `apply_to="rows"` on Amount (xpath on the
`none:` filter); one `ReplyCase` in `reply_cases_filters.py` expecting "It filters single
rows."; update `tests/reply_snapshot.json` and the tool and description snapshots. Existing tests and
reply snapshot lines of quantitative filters on measures get the new sentence.

`tests/LLM_TEST_PLAN.md`, FILT-02: check that the minimum 500 filters single orders
(`none:Amount:qk`) and that the reply says so.

Slow or integration tests: none.
