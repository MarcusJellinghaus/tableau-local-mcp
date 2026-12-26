# Summary: change the formula of an existing calculated field (#116)

## Goal

A new tool `tableau_modify_calculated_field` changes the formula (and, between `integer` and
`real`, the datatype) of an existing calculated field in one call. The field keeps its internal
name, caption and every other setting, so every sheet, formula and filter that uses it keeps
working. Its copies in the whole workbook get the new formula too. A formula that would make the
field refer to itself, directly or through other fields, is refused.

## Architectural / design changes

- **New tool** in `tools/calc_fields.py` (the module of the other calculated-field tools). Inputs
  `filepath`, `datasource_name` (optional), `field_name`, `new_formula`, `new_datatype`
  (optional, `Literal` of the six datatypes of `AddCalculatedFieldInput`). Annotations as
  `tableau_modify_parameter`: not read-only, not destructive, idempotent.
- **Flow of the tool** (every check runs before anything is written; a failure raises
  `ToolFailure` without an `Error:` prefix and leaves the cached workbook unchanged):
  1. `_check_formula(new_formula)` (control characters; runs before the path check)
  2. `_parse_workbook_for_edit`, `_find_datasource`
  3. `_find_calculated_field` (new, private in `calc_fields.py`): `_match` against the
     datasource's direct `class='tableau'` columns only, ref `_escape_name(field_name)` first,
     then `field_name` as given if `_is_name_chain`; no hit → `_match` against all
     `_known_fields` only to choose between "isn't a calculated field" and "unknown field".
     Several hits → error listing the internal names.
  4. datatype rule: only the current type or `integer` ↔ `real`
  5. `_resolve_formula` (from #97) → resolved text and warnings
  6. `_self_reference_chain` (new, `formula_fields.py`) → error naming the chain by caption
  7. set `formula` on the existing `<calculation>` (never rebuilt), `datatype` on the column if
     given
  8. copies from `_dependency_copies(root, ds_name, internal_name)`: `formula` where the copy
     has a `<calculation>`, `datatype` on every copy when `new_datatype` is given
  9. `_store_workbook`; reply with old and new formula by caption (`_shown_formula`), type,
     warnings, save hint
- **Self-reference search** (`formula_fields.py`, two small helpers): one name table per
  non-Parameters datasource built once per call (`{ds name: {stored name: _Field}}`), a
  breadth-first walk over a queue of `(ds name, texts, caption path)` with a visited set keyed by
  `(ds name, internal name)`. A field's texts are the `formula`, `column`, `level` and
  `expression` attributes of its nested `<calculation>` and `<groupfilter>` elements, which covers
  calculated fields, bins, groups and sets. A reference is looked up in its own datasource first,
  then its first chain part as a datasource name (this also handles the field's own datasource
  prefix). A formula `_split_formula` can't split counts as having no references.
- **Shared check** `_is_calculated_field(ds, elem)` in `formula_fields.py`: a direct `<column>`
  of `ds` whose `<calculation>` has `class='tableau'`. Used by the new tool and by
  `_check_new_field_name`.
- **"Already exists" message** of `_check_new_field_name` (shared by
  `tableau_add_calculated_field` and `tableau_add_table_calculation`): the start stays; the end
  names `tableau_modify_calculated_field` only when a matching field is a calculated field,
  otherwise it only says to use a different name.
- No new modules, no new import edges: `tools/calc_fields.py` already imports `formula_fields`
  and `xml_helpers`.

## Files created or modified

Created:
- `tests/tools/test_calc_field_modify.py`: the tool (finding, kept settings, datatype, errors)
- `tests/tools/test_calc_field_modify_copies.py`: copies and second datasource
- `tests/tools/test_calc_field_cycles.py`: self-reference cases through the tool

Modified:
- `src/tableau_local_mcp/formula_fields.py`: `_is_calculated_field`, `_self_reference_chain`
  and its reference helper, the "already exists" message
- `src/tableau_local_mcp/tools/calc_fields.py`: `ModifyCalculatedFieldInput`,
  `_find_calculated_field`, `tableau_modify_calculated_field`
- `tests/test_server.py`, `tests/test_mcp_client.py`: `EXPECTED_TOOL_COUNT` 80 → 81
- `tests/tool_snapshot.json`: regenerated
- `tests/test_failed_calls.py`: one case, `expected=None`
- `tests/test_project_dir.py`: `EXTRA_ARGS` entry
- `tests/schema_cases/cases_datasource.py`: one case
- `tests/test_formula_fields.py`, `tests/tools/test_calc_field_formulas.py`,
  `tests/tools/test_table_calc_formulas.py`: "already exists" texts split
- `README.md`: counts, tool list, "Calculated Fields" category text
- `docs/architecture/architecture.md`: tool count, `formula_fields.py` paragraph
- `tests/LLM_TEST_PLAN.md`: CALC-05 freed, #116 row removed, tool added to the tools table

## Steps

1. The tool: find the field, datatype rule, new formula, reply, and the bookkeeping every new
   tool needs
2. Copies of the field get the new formula and datatype
3. Self-reference search
4. "Already exists" message names the new tool for calculated fields
5. Docs: README, architecture, LLM test plan

## Known limits (stated in the tool description)

- A change of the aggregation level (`[Amount]` → `SUM([Amount])`) is not detected.
- Aliases, filter values and colours that name old results aren't adjusted; extract values
  aren't touched.
- New fields in the formula may be missing from a sheet's dependencies, as in #97.
