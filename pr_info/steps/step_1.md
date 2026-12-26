# Step 1: `tableau_modify_parameter` updates every copy of the parameter

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly: first the
> tests (TDD), then the code, until all checks pass. Keep changes minimal (KISS). Don't change
> the tool's reply, docstring or field descriptions (`tests/tool_snapshot.json` must stay
> unchanged). One commit for this step.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new function `_dependency_copies`
- `src/tableau_local_mcp/tools/parameters.py`: new local function `_update_copies`, called in
  `tableau_modify_parameter`
- `docs/architecture/architecture.md`: add `_dependency_copies` to the `xml_helpers.py` entry
  ("the copies of a field in every `<datasource-dependencies>`, without story-point deltas")
- `tests/schema_cases/schema_case.py`: new function `parameter_copies`
- `tests/test_xml_helpers.py`, `tests/tools/test_parameters.py`,
  `tests/schema_cases/test_schema_cases.py`: new tests

## WHAT

```python
# xml_helpers.py
def _dependency_copies(
    root: etree._Element, datasource: str, column_name: str
) -> list[etree._Element]:
    """Return the copies of a field in every <datasource-dependencies> of the workbook.

    A copy is a <column> named ``column_name`` directly in a
    <datasource-dependencies datasource=``datasource``>: in sheets, dashboards, actions,
    shared views, stories, other datasources or <datasource-relationships>. Copies inside a
    story point's <currentDeltas> or <capturedDeltas> are left out: they hold what that story
    point saved. Names are compared through ``get`` because they may hold apostrophes,
    which an XPath literal can't.
    """

# tools/parameters.py
def _update_copies(root: etree._Element, param_col: etree._Element) -> None:
    """Write the parameter's value, formula, domain type and range or list into its copies."""
```

## HOW

- `parameters.py`: `from copy import deepcopy`; add `_dependency_copies` to the existing
  `from tableau_local_mcp.xml_helpers import ...`.
- In `tableau_modify_parameter`, call `_update_copies(root, target_col)` right after the
  `if not changes: return ...` check and before `_store_workbook`. Nothing else in the tool
  changes.

## ALGORITHM

`_dependency_copies`:
```
copies = []
for deps in root.iter("datasource-dependencies"):
    if deps.get("datasource") != datasource: continue
    if any(a.tag in ("currentDeltas", "capturedDeltas") for a in deps.iterancestors()): continue
    copies += [c for c in deps.findall("column") if c.get("name") == column_name]
return copies
```

`_update_copies`:
```
calc = param_col.find("calculation"); own = param_col.findall("range") + param_col.findall("members")
for col in _dependency_copies(root, "Parameters", param_col.get("name", "")):
    if col.get("value") is not None: col.set("value", param_col.get("value", ""))
    if col.find("calculation") is not None and calc is not None: set its formula = calc.get("formula")
    if col.get("param-domain-type") is not None or col.find("range") is not None or col.find("members") is not None:
        remove col's range/members; set param-domain-type from param_col (pop it if param_col has none); append deepcopy(e) for e in own
```

## DATA

- `_dependency_copies` → `list[etree._Element]`: the copy `<column>` elements in document order;
  `[]` when there are none.
- `_update_copies` → `None`; changes the copies in place.

## TESTS

`tests/schema_cases/schema_case.py`: add `parameter_copies(twb: str) -> str`. It uses
`_replace_once` to add copies of `[Parameter 1]` ("Threshold") to the base workbook text.
Every inserted piece must be valid against the schema; the test below checks that in this
step. If the schema rejects the result, fix the inserted XML here, before writing the other
tests:
- **Sheet 1**: a new `<datasource-dependencies datasource='Parameters'>` after the
  `federated.sales` one in its `<view>`. It holds a full copy (attributes, `<calculation>`,
  `<range>`) plus `default-format='n#,##0'` and a `<column-instance>` after the column. The
  existing `federated.sales` dependencies get a decoy column
  `<column caption='Decoy' name='[Parameter 1]' … value='10'>` with `<calculation formula='10'>`.
- **Sheet 2**: a copy without `value` and without `<calculation>`, with `param-domain-type`
  and `<range>`.
- **Dashboard `Dash`**: an outdated copy (`value='7'`, `formula='7'`, `<range max='50' …>`) in
  a `<datasource-dependencies datasource='Parameters'>` right after `<datasources />`.
- **Sales datasource**: a full copy in a `<datasource-dependencies datasource='Parameters'>`
  after its last `<column>`.

`tests/schema_cases/test_schema_cases.py`:
- `test_parameter_copies_workbook_is_schema_valid`, modelled on
  `test_copies_workbook_is_schema_valid`: write `parameter_copies(BASE_TWB)` with `write_twb`,
  parse it with `_parse_workbook`, assert `schema_errors(path) == []`.

`tests/test_xml_helpers.py`:
- `test_dependency_copies_finds_every_copy_of_a_field`: a small inline workbook with copies of
  `[P's]` in a datasource, a worksheet view and a dashboard. Each copy has its own caption.
  There is also a decoy `[P's]` in another datasource's dependencies, a `[Q]` in the Parameters
  dependencies, and a `[P's]` copy inside `<story-point><currentDeltas><worksheet>`. Call the
  helper with `"[P's]"` and assert the captions returned are exactly the three real copies, in
  document order. The apostrophe proves names are compared with `get()`, not built into an
  XPath string.

`tests/tools/test_parameters.py`. Helpers: `_copies(path)`, which calls `_dependency_copies` on
the cached tree for `[Parameter 1]`, and `_matches(copy, param)`, which compares value (if the
copy has one), formula (if the copy has a calculation), `param-domain-type`, and
`[etree.tostring(e, with_tail=False) for e in range + members]`.
- `test_copies_follow_each_change`, parametrized over call sequences: `new_value`;
  `new_min`/`new_max`/`new_step`; `new_allowed_values`; `new_allowed_values` then `new_min`/
  `new_max` (range → list → range). After the calls there are 4 copies, all `_matches` the
  parameter, and each has at most one `<range>`/`<members>`, as its last child.
- `test_outdated_copy_is_repaired`: a call with only `new_step` → the Dash copy has value and
  formula `10` and the parameter's `max='100'`.
- `test_copy_without_value_or_calculation_stays_without`: after `new_value`, the Sheet 2 copy
  still has no `value` and no `<calculation>`; its domain follows.
- `test_copy_keeps_its_other_settings`: the Sheet 1 copy's caption, datatype, `default-format`
  and its `<column-instance>` stay.
- `test_story_point_values_stay`: insert a storyboard dashboard into `parameter_copies(BASE_TWB)`
  with a story point whose `<currentDeltas>` holds a `<worksheet name='Sheet 1'>` with a
  Parameters copy, and `<datasource name='Parameters'><column name='[Parameters].[Parameter 1]'
  value='10'/></datasource>`. After `new_value='42'`, the `<story-point>` serialises exactly as
  before. This is a plain text edit; the schema isn't checked here.
- `test_same_name_in_other_datasource_stays`: after `new_value='42'`, the decoy in Sheet 1's
  `federated.sales` dependencies still has value and formula `10`.
- `test_unused_parameter_works_as_today`: `BASE_TWB` (no copies), `new_value='42'` → the
  parameter has value and formula `42`, and the reply doesn't start with `Error`.

Slow or integration tests exercising this step: none.
