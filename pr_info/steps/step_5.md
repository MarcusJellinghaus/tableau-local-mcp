# Step 5: `tableau_list_calculated_fields`: names, bins and groups labelled

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_5.md`). Implement
> step 5 only:
> 1. Write the tests.
> 2. Rewrite the reply of `tableau_list_calculated_fields` as name groups (calculated
>    fields, bins, groups), with details for `name` (the `DatasourceSelector.name` field
>    from step 4).
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/calc_fields.py`
- New: `tests/tools/test_calc_fields_compact.py`
- Modified: `tests/tools/test_calc_fields.py`, `tests/tools/test_calc_field_formulas.py`
  and others that assert `# Calculated Fields`, `**Formula:**` or `**Total calculated
  fields:**`; `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
def _calc_columns(ds: etree._Element) -> list[etree._Element]: ...
    # direct <column> children with a calculation element or attribute: the same rule as datasource_info._read_datasource
def _calc_kind(col: etree._Element) -> str: ...        # "bin" | "group" | "calculated"
def _source_caption(root, ds, col) -> str: ...         # caption of a bin's formula field / a group's column
def _calc_details(root, ds, col) -> str: ...
```

## HOW

- `_shown_formula(root, ds, formula)` stays the only way formulas are shown.
- A bin's source is its `formula` (`[Amount]`), a group's source its `column` attribute.
  Both go through `_unbracket(_shown_formula(root, ds, ref))`, so the caption is shown
  where it leads back to the field.
- `_fit_groups` / `_fit` / `_matches` come from `reply_stop`.
- Equal captions: `_field_labels(_datasource_fields(ds))`, both imported from the core
  module `field_columns.py` (step 4), never from `tools/workbook.py`. They run over all
  the datasource's fields, so a calculated field that shares its caption with any field
  is told apart.

## ALGORITHM

```
cols = _calc_columns(ds); none -> "No calculated fields found in datasource '<ds>'."
if name: matches by _matches(name, caption, internal name); no match -> normal reply
    return _fit([_calc_details(...)], head=f"{ds}: {k} of {n} calculated fields match '{name}'", hint="name")
names = _field_labels(...): caption, or "caption [internal]" when two of the datasource's fields share the caption
groups = [("calculated fields", names), ("bins", "<name> (bin of <src>)"), ("groups", "<name> (group of <src>)")], empty groups left out
return _fit_groups(groups, head=f"{ds}: {n} calculated fields", hint="name")
```

## DATA

Overview:
```
Sales: 43 calculated fields
calculated fields (40): Profit Ratio, …
bins (2): Amount (bin) (bin of Amount), …
groups (1): Region (group) (group of Region)
```
`n` equals the count `tableau_read_workbook_structure` gives.

Details:
- calculated field: `Profit Ratio: internal [Calculation_1], real` + newline +
  `formula: SUM([Profit]) / SUM([Sales])`, with the full formula;
- bin: `Amount (bin): internal [Amount (bin)], integer, bin of Amount, size 500` (size or
  size parameter as stored);
- group: `Region (group): internal [Region (group)], string, group of Region`.

## TESTS

`tests/tools/test_calc_fields_compact.py`:
- the overview names every calculated field, bin and group, and the bins and groups
  carry their labels;
- the total equals the number in `tableau_read_workbook_structure`'s datasource line;
- the details of one field show caption, internal name, type and the full formula;
- the shown caption and internal name are accepted by `tableau_modify_calculated_field`
  (internal name) and `tableau_remove_calculated_field` (caption);
- a formula with an ambiguous caption keeps its internal name;
- two calculated fields (and a bin and a group) that share a caption: each overview entry
  shows its internal name too, so the entries differ;
- `name` narrowing, several matches, no match;
- above the stopping point: ends after a complete name, `filter by name`.

Add the `tableau_list_calculated_fields` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
