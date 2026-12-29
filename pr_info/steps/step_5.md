# Step 5 — `tableau_check_workbook` reports a dimension on Tooltip without aggregation

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) only.
Steps 1–4 are done. Write the tests first, then the code. One commit: tests,
implementation, checks passing.

## WHERE

- `src/tableau_local_mcp/checks/references.py` — `tooltip_findings`
- `src/tableau_local_mcp/checks/run.py` — call it in `check_root`, after `field_form_findings`
- `src/tableau_local_mcp/checks/report.py` — `HINTS["tooltip-dimension"]`
- `docs/architecture/architecture.md` — the `checks/` bullet names the new finding
- Tests: `tests/checks/test_tooltip_check.py` (new), `tests/checks/test_check_hints.py`
- `tests/LLM_TEST_PLAN.md` — section "LOOK: encodings, axes, lines, notes, tooltips, themes"

## WHAT

```python
def tooltip_findings(root: etree._Element) -> list[Finding]:
    """Return the dimensions on Tooltip without aggregation, which Tableau draws as an empty sheet."""
```

`HINTS["tooltip-dimension"] = "tableau_add_encoding with encoding_type='tooltip' on the same field"`
(starts with the tool name; does not say to remove the field).

## HOW

`checks/` imports nothing else from the package: the aggregation-off test (`<aggregation
value='false'|'0'/>` in `table/view`) is written again here, in one line. Reuse
`_is_group` from the same module.

## ALGORITHM

```
for sheet in worksheets/worksheet:
    if aggregation off in sheet: continue
    copies = {(ds, column name): column} and instances = {(ds, instance name): instance} from sheet's datasource-dependencies
    for tip in sheet.iterfind(".//pane/encodings/tooltip"):
        ds, name = split tip column "[ds].[name]"; inst = instances.get((ds, f"[{name}]"))
        col = copies.get((ds, inst.column)) if inst is not None else None
        if inst.derivation == "None" and col.role == "dimension" and not _is_group(col): add Finding
```

Finding: `Finding("problem", "tooltip-dimension", f"worksheet {name!r}", f"dimension [{name}] is on Tooltip without aggregation")`.

Not reported: measures (also with `aggregation="none"`), groups (they get `group-form`),
`attr:`/`usr:`/`min:`/`max:` instances, sets (`InOut`), date parts.

## DATA

`list[Finding]`.

## LLM test plan case

One new row in `tests/LLM_TEST_PLAN.md`, after the last `LOOK-` row, numbered next
(`LOOK-NN`), in the table's format (`| id | prompt | expected | mode | |`):

- Prompt: a sheet with one text field on Rows; "When I hover over a mark, it should also
  show <another text field>." Save.
- Expected: the other field on Tooltip as `ATTR(<field>)` (`attr:<field>:nk`), not
  `none:`; with a custom tooltip text, its placeholder is the same `attr:` reference;
  `tableau_check_workbook` reports no problem.

Add the new id to the "Notes, titles, tooltips" coverage row if `tableau_add_encoding`
belongs there, else to the row that lists `tableau_add_encoding`.

## TESTS

- `tests/checks/test_tooltip_check.py` (`check_root` on small trees from `BASE_TWB` or the
  `damage` fixture of `check_samples.py`): reported for `none:Region:nk` and
  `none:Order Date:ok` on Tooltip; not reported for `attr:Region:nk`, a measure `none:Amount:qk`,
  a group, and a sheet with `<aggregation value='false' />` or `'0'`.
- `tests/checks/test_check_hints.py`: `test_tooltip_dimension` — `_hinted("tooltip-dimension",
  tableau_add_encoding)`; damage the demo sample by inserting
  `<tooltip column='[{DS}].[none:Product:nk]' />` into Sheet 1's `<encodings>` (the
  `none:Product:nk` instance exists already); `_repaired(..., tableau_add_encoding,
  AddEncodingInput, encoding_type="tooltip", field_name="Product", **SHEET)`.
- The schema cases already prove that the tools' own output adds no such finding.
- `tests/LLM_TEST_PLAN.md`: documentation only, no automated test.

Slow / integration tests: none.
