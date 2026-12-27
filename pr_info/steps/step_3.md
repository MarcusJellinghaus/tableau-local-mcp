# Step 3 — Measure prefixes: one rule, corrections and notes

Rows 6 and 7; decisions 1, 2, 12, 13.

## LLM prompt

Read `pr_info/steps/summary.md` (design points 2 and 4) and this file. Implement step 3
only, test first: write `tests/tools/test_measure_prefixes.py`, then the code. Update the
existing tests that expect `usr:` for a row-level formula. Commit once all checks pass.

## WHERE

- `src/tableau_local_mcp/field_lookup.py`: `_is_aggregated`, `_measure_prefix`,
  `_field_info`, `_check_sheet_fields`, `_add_dependencies`
- `src/tableau_local_mcp/set_xml.py`: `_ranking_expression`
- `src/tableau_local_mcp/field_refs.py`: `_field_matcher`
- tools that add the notes to their reply: `worksheets_create.py`, `worksheets_modify.py`
  (modify and reorder), `worksheets_combo.py`, `encodings.py`, `filters_worksheet.py` (both
  add tools), `sorts.py`, `annotations.py` (reference line), `tooltips.py`
- `tools/sets.py`: the docstring sentence "a calculated measure ranks as it is"
- wording that must follow `_measure_prefix` (row-level calculations now get `sum:`/`ctd:`,
  only aggregated ones `usr:`): the `_resolve_field_ref` docstring in `tools/tooltips.py`
  (the "usr = user calculation (calculated field)" key and the "usr:… for calculated
  measures" example) and the comment at `tools/sorts.py:167`

## WHAT

```python
def _is_aggregated(col: etree._Element, seen: frozenset[str] = frozenset()) -> bool
def _measure_prefix(col: etree._Element) -> str              # "usr" | "sum" | "ctd"
def _check_sheet_fields(infos: Iterable[dict[str, Any]]) -> list[str]
def _add_dependencies(view, ds, infos) -> list[str]           # was None; returns the notes
```

`_field_info` keeps its signature.

## HOW

- `_is_aggregated`: only a column whose `<calculation>` has `class='tableau'` can be
  aggregated. Its datasource is `next(col.iterancestors("datasource"), None)`. The callback
  given to `_is_aggregate` looks up a one-name chain among the datasource's direct
  `<column>`s by stored name and recurses with `seen | {name}`. It returns False for a
  chain of another datasource, for a name in `seen`, and when there is no datasource (a
  column without a parent is judged by its own formula).
- `_measure_prefix`: `usr` when aggregated, `sum` for datatype `real`/`integer`, else `ctd`.
- `_field_info` defaults: table → `cnt`; measure → `_measure_prefix`; dimension → `none`.
  Explicit prefixes (not for the table column): aggregated and base prefix ≠ `usr` → `usr`;
  not aggregated and base prefix `usr` → the default. Outer table-calc prefixes stay.
- `_ranking_expression(col)`: `{"usr": name, "sum": f"SUM({name})", "ctd": f"COUNTD({name})"}`
  keyed by `_measure_prefix(col)`. This covers `tableau_add_set` and
  `tableau_modify_set (new_top_by_field)`.
- `tableau_add_encoding`: unchanged call; the correction comes from `_field_info`.
- `tableau_add_sort`, sort-by field: pass `(prefix,)` when `sort_aggregation` is in
  `params.model_fields_set` or the field is no measure (today's `sum:` default for those);
  else `()`, so the default rule applies without a note.
- `_field_matcher`: an explicit input matches the stored `qualified_name` or
  `typed_name`, so the remove tools still find a reference an older version wrote.
- Every tool listed under WHERE passes the notes into `_reply(head, *notes)`. Tooltips:
  `_build_tooltip_xml` and `_resolve_field_ref` take a `notes: list[str]`, and
  `_resolve_field_ref` extends it with `_check_sheet_fields([info])`. The reference line
  calls `_check_sheet_fields([info])`.

## ALGORITHM

```
default = "cnt" if table else _measure_prefix(field) if measure else "none"
used = list(prefixes) or [default]
if prefixes and not table:
    agg = _is_aggregated(field)
    if (agg and used[-1] != "usr") or (not agg and used[-1] == "usr"): typed = used[:]; used[-1] = "usr" if agg else default
build qualified names from used (as today); if typed: typed_name and note from typed
```

## DATA

The `_field_info` dict gains two keys:
- `note: str`: `""`, or e.g. `"Wrote sum:Net Amount:qk, not usr:Net Amount:qk: 'Net Amount' is calculated per row."` / `"... 'Profit Ratio' is already aggregated."`
- `typed_name: str`: the qualified name as typed; `""` without a correction.

`_check_sheet_fields` returns the non-empty notes, each once, in input order.

## TESTS

- New `tests/tools/test_measure_prefixes.py`, one test per place:
  - create worksheet: a row-level calculated measure → `sum:`; an aggregated one → `usr:`;
    a text measure (raw, made a measure with `tableau_convert_field_role`) and a row-level
    text calculation → `ctd:`
  - `measure_filter` (WS-10): the Measure Names members use `sum:`
  - typed `usr:<row-level>:qk` → `sum:` and a note; typed `sum:<aggregated>:qk` → `usr:` and a note
  - modify worksheet, reorder shelves, combo chart, range filter, reference line, tooltip,
    action mapping: a row-level calculated measure gets `sum:`
  - encoding with `aggregation='sum'` on an aggregated field → `usr:` and a note; without
    `aggregation` → `usr:`, no note
  - sort by an aggregated field: default `sort_aggregation` → `usr:`, no note (row 7);
    `sort_aggregation='avg'` given → `usr:` and a note
  - Top N set (`tableau_add_set`, `tableau_modify_set` with `new_top_by_field`): row-level
    → `SUM([..])`, aggregated → `[..]`, text → `COUNTD([..])`
  - `tableau_remove_worksheet_filter` with the typed input `usr:<field>:qk` (not the plain
    name, which matches any prefix anyway) still removes an old `[ds].[usr:<field>:qk]`
    filter on a row-level field, through `typed_name`
- Change: `tests/test_field_lookup.py`, `tests/test_field_refs.py`,
  `tests/tools/test_dashboard_filter.py`, `tests/tools/test_field_refs_writing.py`, and any
  other test that expected `usr:` for a row-level formula.
- `tests/description_snapshot.json`: the new `tableau_add_set` sentence ("an aggregated
  calculation ranks as it is, any other measure by its SUM, text by COUNTD").
- Slow or integration tests: `tests/schema_cases/` (schema and checker after every
  changing tool, reply snapshot), `tests/test_tool_snapshot.py`,
  `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`; raise it if the new text passes it).
