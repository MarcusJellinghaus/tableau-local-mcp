# Step 2: The refusal in the new core module `field_removal.py`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 2 only. TDD: write the
tests first, then the module. One commit for the step. The tools don't call the module yet.

## WHERE

- New: `src/tableau_local_mcp/field_removal.py`
- `.importlinter`: a new layer line `field_removal` directly above
  `action_describe | field_uses`
- `docs/architecture/architecture.md`:
  - a bullet for `field_removal.py` after the `field_uses.py` bullet
  - in the import rules sentence: `field_removal` → `field_uses`, `field_reading`,
    `formula_fields`, `set_xml` and `xml_helpers`
- New: `tests/removal_samples.py` (XML snippets and edits on `BASE_TWB`, shared with steps 3–7)
- New: `tests/test_field_removal_refusal.py`

## WHAT

```python
# (kind, place) pairs a tool can change; every other place: "no tool can change it"
_CHANGEABLE: frozenset[tuple[str, str]]

def _refuse_if_used(root: etree._Element, ds: etree._Element, elem: etree._Element) -> list[_Use]:
    """Raise ToolFailure when a direct use with role "use" exists; else return all uses."""

def _refusal(root, ds, elem, uses: list[_Use]) -> str:      # the error text
def _hint(ds, elem, uses: list[_Use]) -> str | None:        # the one hint line
```

`_refuse_if_used` returns the uses so that step 3 can build the folder note from them without
a second search.

`_CHANGEABLE` content, kinds and places as `_find_uses` writes them:

| Kind | Places |
|---|---|
| sheet | rows, columns, filter, condition, Top N, sort, reference line, title, tooltip text, annotation, table calculation, and every encoding place (colour, size, label, detail, shape, tooltip, angle, path, …: take them from `_ENCODINGS` and the pane encoding tags the tests use) |
| dashboard | filter card, parameter control, text |
| datasource | filter, condition, Top N (all datasource filters: `tableau_remove_datasource_filter` removes them) |
| action | the six action places of `_ACTION_PLACES`, only for workbook-level actions |
| formula | formula |
| bin | bin |
| group | group |
| set | set definition |
| parameter | parameter values |

`table calculation` is changeable: taking the instance off the shelf removes its addressing.
`parameter values` (a parameter bound to the field) is changeable with
`tableau_remove_parameter` on that parameter.

Not in the set, so "no tool can change it": pages, subtotals, label text, Measure Values (…),
extract filter, custom SQL, default sort with `using`, relationship, blending, shared filter,
every story place but `story point value`, every `… in the … layout` place, every
`other: …`, and every use in a datasource-level action.

`story point value` (step 1) never refuses: the issue's "Leave" decision keeps values stored
per story point, and a field used only there counts as unused. `_refuse_if_used` leaves
these uses out of `blocking`; they are still returned with the other uses.

Workbook-level and datasource-level actions both have kind `action`, and `_Use` holds no
element, so the caption alone can't tell them apart. `_refusal` decides by where the action
sits: it collects the captions (else names) of the actions under `./actions/*` of the root
(workbook level) and of the actions under `./datasources/datasource/actions/*`, the place
`_Scanner._owner` accepts as a datasource action (`grand is ctx.ds`). An action use is
changeable only when its name is among the workbook-level captions and not among the
datasource-level ones. A caption held by both levels counts as datasource level, so the
error refuses too often rather than too rarely (#100).

## HOW

- Imports: `_find_uses`, `_Use` from `field_uses`; `_all_fields` from `field_reading`;
  `_is_calculated_field`, `_PARAMETERS` from `formula_fields`; `_sets`, `_set_form` from
  `set_xml`; `_ds_label` from `xml_helpers`.
- `_find_uses` raises `ValueError` for a second column with the same internal name. Catch
  exactly that and raise `ToolFailure(f"Datasource '{label}' holds two fields named {name}; remove or rename one in Tableau first.")`.
  If `_find_uses` raises no `ValueError` for that case, write one line to
  `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
uses = _find_uses(root, ds, elem)              # ValueError -> ToolFailure
blocking = [u for u in uses
            if u.direct and u.role == "use" and u.place != "story point value"]
if not blocking: return uses
group blocking by kind (first-seen order); per kind: names in order, places per name
per kind: at most 10 names, then "and N more"; mark a place outside _CHANGEABLE "no tool can change it"
raise ToolFailure(head line + no-tool line + "Removing the sheet also works." if any sheet
                  + "See every use with tableau_get_field_dependencies." if any kind > 10
                  + _hint(...))
```

## DATA

- Error text: see "Error format" in the summary. Names are captions; the workbook kind (name
  `""`) is written `the workbook (shared filter)`.
- `_hint`:
  - `_is_calculated_field(ds, elem)` → `To change only the formula, use tableau_modify_calculated_field.`
  - `elem in _sets(ds)` and `_set_form(elem) != "other"` → `To change the set in place, use tableau_modify_set.`
  - otherwise, if every blocking use has kind `formula` and the element is a group, bin or
    parameter → `Add a new one under another name, change the formulas with tableau_modify_calculated_field, then remove the old one.`
  - else no hint.

## TESTS

`tests/test_field_removal_refusal.py`, workbooks built from `BASE_TWB` with the snippets in
`tests/removal_samples.py`, parametrised where cases differ only in data:

- a calculated field on Rows: refused; text names the sheet and `rows` and
  `tableau_modify_calculated_field`
- a field on a sheet, in a bin and in a datasource filter: all three named, grouped by kind
- a parameter used only by a formula: the hint "add a new one under another name …"
- a set used by a formula, manual form: names `tableau_modify_set`; a condition set: doesn't
- a group and a bin used by a formula: refused, with the "add a new one" hint
- unused, and used only by `describes` / `organised in` uses or indirectly: no refusal,
  the uses are returned
- a parameter used only in values stored per story point (the parameter form of `_STORY` in
  `tests/tools/test_parameters.py`): not refused; the `story point value` use is returned
- a datasource filter with a condition and one with a Top N on the field: refused, and
  neither is marked `no tool can change it`
- a hidden field in use: refused
- pages, a combo chart's leftover measure (`other: pane`), a datasource-level action, a
  parameter control in a phone layout: each `no tool can change it`
- a table calculation addressing the field, and a parameter bound to the field (`parameter
  values`): refused, and neither is marked `no tool can change it`
- a workbook-level action and a datasource-level action with the same caption, both using
  the field: the datasource-level use is marked `no tool can change it`; a workbook-level
  action alone with that caption is not
- a place on a sheet: `Removing the sheet also works.`
- 12 sheets use the field: 10 names, `and 2 more`, the pointer to
  `tableau_get_field_dependencies`; 100 uses stay under 600 characters
- the same caption in a second datasource: no refusal; a highlight action naming the caption
  in the other datasource: refused
- two columns with the same internal name: `ToolFailure` naming the clash
- the module has its layer: lint-imports passes

Slow or integration tests: none.
