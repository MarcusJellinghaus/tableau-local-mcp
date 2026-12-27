# Step 4: Fields of a highlight action (`highlight_fields` on `tableau_add_action`)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then issue #216 (section "3. Choose the field
a highlight uses" and its table under "Decisions from the analysis"). Implement this step
only, test first: write the tests, see them fail, then implement. Finish with all project
checks passing and one commit.

## WHERE

- `src/tableau_local_mcp/tools/actions.py`: input, checks, caption helper, listing, shorter
  docstring
- `src/tableau_local_mcp/action_xml.py`: `_side_datasource` message
- `src/tableau_local_mcp/action_describe.py`: `captions` key
- `src/tableau_local_mcp/describe/markdown_sheets.py`: `_action_text`
- New test file `tests/tools/test_highlight_fields.py`
- `tests/schema_cases/cases_dashboards.py`, `tests/reply_snapshot.json`,
  `tests/tool_snapshot.json`, `tests/description_snapshot.json`; existing tests of the
  `_side_datasource` message and of the listings
- `README.md` (lines of `tableau_add_action`, `tableau_list_actions`),
  `tests/LLM_TEST_PLAN.md` (DASH-09), `docs/architecture/architecture.md`
  (`action_describe.py`: the captions)

## WHAT

- `AddActionInput.highlight_fields: list[str] | None = Field(default=None, description=…)`,
  about 150 characters, e.g. "Highlight only: the fields that light up, e.g. ['Region'] or
  ['mn:Order Date:ok'] for a month. Omit for all shared fields."
- `_check_unused_inputs`: `highlight_fields` (non-empty) with `url` or `filter` →
  `"highlight_fields is not used by <kind> actions; omit it."`
- New helper in `actions.py`:

  ```python
  def _highlight_captions(
      root: etree._Element, fields: list[str], sources: list[str], targets: list[str]
  ) -> tuple[list[str], list[str]]:
      """Resolve the fields of a highlight to the captions Tableau writes; return (captions, notes)."""
  ```

- `_side_datasource`: message becomes
  `"Worksheets <a, b> use different datasources (<x, y>); an action's fields must come from one."`
- `_describe_action`: new key `"captions"`: for an `<action>`, the comma-split, stripped,
  non-empty items of `command/param[@name='field-captions']`; [] otherwise.
- `_action_line` (`actions.py`) and `_action_text` (`markdown_sheets.py`): when
  `desc["captions"]` and not `desc["mappings"]`, add `fields <a>, <b>` (through `_quoted` in
  the tool, as the other names) at the place the mappings go.
- Docstring of `tableau_add_action`: drop the XML example (the ``Creates action XML …`` block);
  keep the free text about URLs, mappings and sheets, add one sentence: "highlight_fields
  writes the fields' captions; date parts as MONTH(Order Date)." `tableau_list_actions`
  description: say that the fields of a highlight are listed.

## HOW

In `tableau_add_action`, after the mapping pairs:
`if params.highlight_fields: captions, notes = _highlight_captions(root, params.highlight_fields, source_ws_actual, target_ws_actual)`,
then pass `captions` to `_add_command` (the existing argument writes `field-captions` instead
of `special-fields=all`) and `*notes` to `_reply`.

## ALGORITHM

`_highlight_captions`:

```
ds, ds_name = _side_datasource(root, sources)
for each field: info = _resolve_sheet_field(root, field, ds, ds_param=False); None → "Field '<f>' not found in datasource '<ds_name>'."
col = info["column_elem"]; label = col caption or info["internal_name"]
refuse: col.tag == "group" (set), col role == "measure", "," in label
date (datatype date/datetime): derivation must be Year/Quarter/Month/Week/Day → caption f"{derivation.upper()}({label})", else refuse "give a date part such as mn:<label>:ok"
note when no source or target sheet's view dependencies (datasource ds_name) hold a <column> with col's name
return captions without duplicates, notes
```

## DATA

- XML: `<param name='field-captions' value='Region,MONTH(Order Date)' />` between `exclude`
  and `target`, as `_add_command` writes it.
- Note: `No source or target sheet uses 'Segment', so the highlight has no effect there yet.`
- Listing: `Hover Region: Highlight, On Hover; Sheet 1 → Sheet 2; fields Region`

## TESTS

`tests/tools/test_highlight_fields.py` (fixture `action_workbook`):

- `highlight_fields=["Region"]` → `field-captions` = `Region`, no `special-fields`; without
  the input (or with `[]`) → `special-fields=all` as today.
- a date part `mn:Order Date:ok` → `MONTH(Order Date)`; `yr:` → `YEAR(…)`.
- a group and a bin are accepted by caption.
- refused, nothing changes: a set, a measure, a truncated date (`tmn:…`), a plain date, a
  caption with a comma, an unknown field, `highlight_fields` on a filter and on a URL action.
- a field no source or target sheet uses → accepted, with the note.
- `tableau_list_actions` shows `fields Region` for the highlight, and nothing new for a filter
  action with mappings; the describe command's action line likewise.
- the new `_side_datasource` message (adapt the existing tests of the old text).

Schema case in `cases_dashboards.py`: highlight with `highlight_fields`, xpath on the
`field-captions` param. Update the snapshots; check that the tool list got smaller.

`tests/LLM_TEST_PLAN.md`, DASH-09: also check the field of the highlight (`field-captions`
names Product).

Slow or integration tests: none.
