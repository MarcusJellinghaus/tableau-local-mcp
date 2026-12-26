# Summary — #113: Filters and sets silently ignore criteria they can't combine

## Problem

`tableau_add_datasource_filter`, `tableau_add_worksheet_filter` and `tableau_add_set`
pick the first kind of criteria they find and drop the other inputs without a word.
For example, a set given `members` and `top_n` becomes a manual set and the Top N inputs are lost.

## Goal

When the chosen or implied kind of filter or set doesn't use an input, the tool returns an
`Error …` text that names **all** such inputs, and the workbook stays unchanged.
An empty list or an empty text counts as not given.

## Design

One small `_check_unused_inputs(params) -> str | None` per tool module, as in
`tools/actions.py`. Tool modules may not import each other (`.importlinter`,
contract `tools-independent`), so there is no shared helper; each module joins the
names inline (`a`, `a and b`, `a, b and c`).

The check runs right after `_parse_workbook_for_edit`, before any lookup or change,
the same as in `tableau_add_action`. The input schemas (pydantic models) stay unchanged.
Only the tool docstrings get one sentence saying that inputs of different kinds are an error.

| Tool | Kinds | Rule | Error text |
|---|---|---|---|
| datasource filter | include (`include_values`), exclude (`exclude_values`), range (`min_value`/`max_value`) | more than one kind given → error naming every given input | `Error: include_values and min_value can't be combined; give only one kind.` |
| worksheet filter | the caller picks the kind with `filter_type` + `mode` | a module-level table `(filter_type, mode) → inputs it uses`; given minus used → error | `Error: min_value and max_value are not used by categorical filters with mode 'include'; omit them.` |
| set | manual (`members`), Top N (`top_n`, `top_by_field`, `top_direction == "bottom"`) | `members` plus any Top N input → error naming every given input | `Error: members and top_n can't be combined; give only one kind.` |

Notes:

- **Worksheet filter, order of checks:** unknown `filter_type` → unknown `mode` → unused
  inputs (all three in `_check_unused_inputs`) → missing inputs (the existing checks in the
  build branches, unchanged). `filter_type` and `mode` are compared in lower case. The
  existing unknown-mode / unknown-type `else` branches in the build code can no longer be
  reached; they stay, to keep the diff small for the PRs that rebase on these files
  (#88, #93, #96, #106).
- **Worksheet filter wording:** the error always names the mode. Without it, the error for
  `values` with mode `all` would wrongly say that categorical filters don't use `values`.
  This extends the example in the issue (`… by categorical filters; omit it.`).
- **Set, `top_direction`:** `"top"` and `""` don't count as given. The existing
  "must be 'top' or 'bottom'" check lets `""` pass when `members` is given; for a Top N set
  `""` stays an error, and any other text is an error in both cases. `_check_unused_inputs`
  runs before this check and before the `top_by_field` lookup, so an unknown
  `top_by_field` next to `members` gets the "can't be combined" error, not "not found".
- `values=[""]` counts as given (not part of this issue).

## Files

Modified:

- `src/tableau_local_mcp/tools/filters_datasource.py`: `_check_unused_inputs`, call in `tableau_add_datasource_filter`
- `src/tableau_local_mcp/tools/filters_worksheet.py`: `_USED_INPUTS` table, `_check_unused_inputs`, call in `tableau_add_worksheet_filter`
- `src/tableau_local_mcp/tools/sets.py`: `_check_unused_inputs`, call in `tableau_add_set`, relaxed `top_direction` check
- `tests/tools/test_filters_datasource.py`
- `tests/tools/test_filters_worksheet.py`
- `tests/tools/test_sets.py`

Created: none (apart from these plan files). No new modules or packages.

## Steps

1. Datasource filter: `pr_info/steps/step_1.md`
2. Worksheet filter: `pr_info/steps/step_2.md`
3. Set: `pr_info/steps/step_3.md`

Each step is one commit: tests first, then the code, with all checks passing.
