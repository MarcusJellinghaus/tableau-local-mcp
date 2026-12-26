# Issue #108: Removing something still in use breaks sheets without a warning

## Goal

`tableau_remove_calculated_field`, `tableau_remove_parameter` and `tableau_remove_set` look for
uses first. A direct use with role `use` makes the tool refuse: nothing changes, and the error
says by kind and caption what has to be removed or changed first. Something unused is removed
together with its copies and the entries that only describe or organise it. A new parameter
never gets a `[Parameter N]` name that the workbook still mentions.

The issue (#108) holds the full decision table; it is the reference for every detail not
repeated here.

## Architectural / design changes

- **New core module `field_removal.py`.** It has its own import-linter layer, directly above
  `action_describe | field_uses`. It holds three things:
  - `_CHANGEABLE`: the fixed set of `(kind, place)` pairs that a tool can change. Every other
    place, including `other: …`, gets "no tool can change it". No tool names are stored
    per place: the issue's example error names none, and a set can't drift out of sync with
    the tool list.
  - `_refuse_if_used(root, ds, elem)`: the one function that writes the refusal for all
    three tools. It calls `_find_uses`, keeps the direct uses with role `use` except those
    with the place `story point value`, and picks the hint from the element itself, so the
    tools pass no hint text.
  - `_remove_with_copies(root, ds, elem)`: the one function that cleans up. A small data table
    of `(xpath, attribute or text)` places feeds one loop that matches through
    `_resolve_chain`, plus three special cases: the `<column>` copies (`_dependency_copies`),
    the column instances, and an emptied `<default-sorts>`.
  - `_remove_unused(root, ds, elem) -> str`: the single entry point the tools call. Order:
    refuse → clean up → remove the element. It returns the one-line folder/hierarchy note,
    built from the `organised in` uses the search already returned.
- **`field_uses.py`: one small change (decision from the plan review).** A dashboard zone
  inside `<devicelayout>` gets its own place text, e.g. `parameter control in the phone
  layout`. The search can't tell these zones apart today, and the issue wants their own
  place text. References inside a story point's `<currentDeltas>` / `<capturedDeltas>` get
  the place `story point value` instead of `other: …`; the refusal leaves that place out, as
  the issue's "Leave" decision requires. `tableau_get_field_dependencies` shows both new
  texts too. Nothing else in the search changes.
- **Tools:** each of the three remove tools finds its element as before (the set with
  `_find_set`), then calls `_remove_unused`. `tableau_remove_set` now removes only sets.
- **`_next_parameter_name(root)`** serialises the workbook once, percent-decodes it, and takes
  the lowest N whose `[Parameter N]` occurs nowhere, ignoring case.
- **Errors** raise `ToolFailure` without an `Error:` prefix, before `_store_workbook`. The
  `ValueError` that `_find_uses` raises for a second column with the same internal name
  becomes a `ToolFailure` naming the clash.
- **#179** (short replies) is still open. This branch keeps today's reply format; whichever PR
  lands second adapts.

## Error format (target)

```
Can't remove 'Net': first remove it from sheet 'P' (rows), bin 'NetBin' and datasource 'Sales' (filter).
Sheet 'Q' (pages): no tool can change it. Removing the sheet also works.
To change only the formula, use tableau_modify_calculated_field.
```

- Grouped by kind, captions only, at most 10 names per kind, then `and N more`. More than 10
  names in any kind adds: `See every use with tableau_get_field_dependencies.`
- Hints, chosen by the element:
  - calculated field (`_is_calculated_field`) → `tableau_modify_calculated_field`
  - set with `_set_form(group) != "other"` → `tableau_modify_set`
  - group, bin or parameter whose refusing uses are all formulas → "add a new one under
    another name, change the formulas with `tableau_modify_calculated_field`, then remove the
    old one"

## Files

Created:

- `src/tableau_local_mcp/field_removal.py`
- `tests/test_field_removal_refusal.py`
- `tests/test_field_removal_cleanup.py`
- `tests/removal_samples.py` (shared XML snippets for the removal tests, built on `BASE_TWB`)
- `tests/schema_cases/cases_removal.py`
- `tests/tools/test_calc_field_remove.py`
- `tests/tools/test_parameter_remove.py`
- `tests/tools/test_set_remove.py`

Modified:

- `src/tableau_local_mcp/field_uses.py` (device-layout place text)
- `src/tableau_local_mcp/tools/calc_fields.py`
- `src/tableau_local_mcp/tools/parameters.py`
- `src/tableau_local_mcp/tools/sets.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/test_field_uses_places_workbook.py`
- `tests/schema_cases/test_schema_cases.py` (registers `cases_removal`)
- `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`, only if the new sentences need it)
- `tests/tool_snapshot.json` (only if the snapshot test fails)
- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`

## Steps

1. Device-layout zones and story-point values get their own place text in the use search.
2. `field_removal.py`: the refusal (`_CHANGEABLE`, `_refuse_if_used`), layer, docs.
3. `field_removal.py`: the clean-up (`_remove_with_copies`) and the entry point
   `_remove_unused`.
4. `tableau_remove_calculated_field` uses `_remove_unused`.
5. `tableau_remove_parameter` uses `_remove_unused`.
6. `_next_parameter_name` skips every name the workbook still mentions.
7. `tableau_remove_set` removes only sets and uses `_remove_unused`.
8. LLM test plan: PAR-05 runs, SET-08 added.
