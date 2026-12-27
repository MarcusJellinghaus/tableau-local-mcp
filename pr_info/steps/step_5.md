# Step 5: docs and the LLM test plan

Read `pr_info/steps/summary.md` first. Steps 1 to 4 are done; the server has 76 tools.

## LLM prompt

> Implement step 5 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_5.md`:
> update `README.md`, `docs/architecture/architecture.md` and `tests/LLM_TEST_PLAN.md` for
> `tableau_set_field_properties` and `field_rename.py`. One commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`
- `tests/LLM_TEST_PLAN.md`

## WHAT

- `README.md`: the count 80 → 76 (badge, the three sentences, the folder tree line); the five
  tool lines become one: `tableau_set_field_properties`: rename a field and set its
  description, hidden flag, default aggregation, role and geographic role.
- `architecture.md`:
  - "The server has 80 tools" → 76.
  - `field_columns.py`: "the seven field property tools (hide, description, default
    aggregation, role, geographic role, alias, default format)" → "the three field property
    tools (`tableau_set_field_properties`, alias, default format)".
  - New entry `field_rename.py`: `_placeholder_re` (the placeholder forms) and
    `_link_captions` (the names a link's placeholders hold, used by the scan) and `_rename_field` (caption on the column and its copies, `field-captions` and URL
    placeholders of the actions whose source sheets use the datasource and of the
    datasource's own actions; old name kept beside the new one when another datasource on
    those sheets has it; web page URLs and story point values only reported).
  - `field_uses.py`: the placeholders include the function forms.
  - `formula_fields.py`: `_check_new_field_name` with `own`.
  - Import rules: `field_rename` → `action_xml`, `formula_fields`, `xml_helpers` and
    `formula_text`; `field_uses` → also `field_rename`.
- `LLM_TEST_PLAN.md`: every old tool name in the tool lists → `tableau_set_field_properties`;
  SAVE-06's check becomes a real rename: "Tax is renamed to VAT with
  `tableau_set_field_properties`, then removed. With nothing changed compared to the file: no
  write, no backup, no error".

## HOW

Text only. Search the three files for each old tool name and for `80` before finishing; none
may remain.

## ALGORITHM

none

## DATA

none

## TESTS

None to write. The full test suite still passes. Slow or integration tests: none.
