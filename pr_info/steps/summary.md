# #265: describe_workbook shows a sheet's dashboards, calculated fields and fit; small fixes

Part of epic #262. Issue #265 holds the requirements and decisions; where a step and the
issue differ, the issue wins.

## Goal

An LLM sees what it needs before a change, and the replies after a change are clear.

## Steps (one commit each)

| Step | Content |
|---|---|
| [1](step_1.md) | `describe_workbook`: fit of a sheet's own tab and of worksheets on a dashboard |
| [2](step_2.md) | `describe_workbook`: a worksheet's dashboards, stories and calculated fields |
| [3](step_3.md) | `add_mark_property`: `Replaced <old> with <new>` and `No change` |
| [4](step_4.md) | `add_mark_property`: say that a color, size or shape legend is hidden |
| [5](step_5.md) | Months: a hint for `MONTH(…)` and descriptions of `mn:` / `tmn:` |
| [6](step_6.md) | LLM test cases READ-11 and WS-15 |

## Design changes

No new tool, module, layer or dependency. `.importlinter` stays as it is.

- **Fits** (`dashboard_fits.py`): one function turns a stored `<zoom>` into the word the
  `fit` input takes; it serves sheet windows and dashboard viewpoints. The module still
  imports nothing from the package.
- **Item lines** (`dashboard_layout_xml.py`): `_format_zone_block` takes the fits as an
  optional argument. Only `describe_workbook` passes it, so the replies of the dashboard
  tools and the `describe` command don't change.
- **Sheet places** (`tools/describe_workbook.py`): dashboards and stories come from the same
  reading of "which sheets does a board show" as the overview line. Calculated fields come
  from what `_analyze_worksheet` already read, plus `_measure_values`; never from
  `datasource-dependencies`, which keeps replaced fields.
- **add_mark_property** (`tools/encodings.py`): the same field again leaves the element in
  place, and the tree hash decides `No change`, as in `modify_shelves`.
- **Month hint** (`field_refs.py`): returns a sentence or `""` and never raises. The tools
  append it to their existing "not found" error, so lookup stays unchanged and a field
  really named `MONTH(Order Date)` still works.

## Choices where the issue leaves room

- The legend note also appears on a `No change` reply.
- Long lists use `_wrap`, so they read `dashboards (2): A, B`; stories get their own line.
- `measure_values` of `modify_shelves` gets no month hint.
- WS-15 has a setup (`Net Amount`), because `demo.twbx` has only one measure.

## Files

Created:

- `pr_info/steps/summary.md`, `step_1.md` to `step_6.md`
- `tests/tools/test_describe_sheet_places.py` (steps 1, 2)
- `tests/tools/test_month_hint.py` (step 5)

Modified:

- `src/tableau_local_mcp/dashboard_fits.py` (1)
- `src/tableau_local_mcp/dashboard_layout_xml.py` (1)
- `src/tableau_local_mcp/tools/describe_workbook.py` (1, 2)
- `src/tableau_local_mcp/tools/encodings.py` (3, 4)
- `src/tableau_local_mcp/field_refs.py` (5)
- `src/tableau_local_mcp/tools/worksheet_shelves.py` (5)
- `src/tableau_local_mcp/tools/worksheets_create.py` (5)
- `src/tableau_local_mcp/tools/worksheets_combo.py` (5)
- `README.md` (1 to 5), `docs/workbook-structure.md` (2),
  `docs/architecture/architecture.md` (1, 5)
- `tests/test_field_refs.py` (5), `tests/tools/test_encoding_legends.py`,
  `tests/tools/test_encodings.py`, `tests/tools/test_tooltip_dimensions.py`,
  `tests/schema_cases/reply_cases_marks.py` (3, 4), existing `describe_workbook` tests with
  exact replies (1, 2)
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`, `tests/reply_snapshot.json`
  (regenerated where a step changes them)
- `tests/LLM_TEST_PLAN.md`, `tests/llm_test_setups.py` (6)

## Constraints for every step

- The tool list stays within `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`); keep added
  description text short, because #211, #266 and #267 share the free room. Don't raise it.
- Files stay within 600 lines. Tool modules don't import each other.
  `docs/architecture/architecture.md` has only 7 free lines for steps 1 and 5 together:
  extend existing entries briefly.
- Docstrings describe what the code does, without naming issues.
- If #211 has changed `describe_workbook` in the meantime, keep its behaviour.
