# Step 6: Tool rewrite

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 6 only: rewrite
`src/tableau_local_mcp/tools/field_dependencies.py` on top of `_find_uses`, with the new
optional `datasource_name`, the name lookup, the errors and the grouped reply. Write
the tests first, then the code. Update the snapshot, `README.md` and the architecture doc.
One commit.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py`
- `tests/tools/test_field_dependencies.py` (rewritten)
- `tests/tools/test_action_listing.py` (`_action_refs` reads the new reply)
- `tests/tool_snapshot.json` (regenerate with `UPDATE_TOOL_SNAPSHOT=1`, review the diff)
- `README.md` (tool line), `docs/architecture/architecture.md` if it names the tool

## WHAT

```python
class FieldDependenciesInput(BaseModel):
    filepath: WorkbookPath
    field_name: str          # field, parameter or set; caption or internal name
    datasource_name: str | None = None   # "If omitted, every datasource that has it."

def _targets(root, field_name, datasource_name) -> list[tuple[etree._Element, etree._Element]]: ...
def _format_block(root, ds, elem, uses: list[_Use]) -> str: ...
async def tableau_get_field_dependencies(params: FieldDependenciesInput) -> str: ...
```

## HOW

Imports `_find_uses`, `_Use`, `_all_fields` from `field_uses`; `_match`, `_Field` from
`formula_fields`; `_escape_name`, `_unbracket` from `formula_text`; `_ds_label` from
`xml_helpers`. The docstring says what is found, that parameters and sets are accepted,
and the blind spots once: fields in custom SQL, other workbooks on a published
datasource; parameters in custom SQL are found. Keep the tool list under
`TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`): shorten the text, don't raise the limit.

## ALGORITHM

`_targets`:
```
for each top-level ds (Parameters included), kept by datasource_name (internal name or caption, ignoring case):
    fields = _all_fields(ds)          # from field_uses, not built again here
    hits = _match(fields, text) or _match(fields, _escape_name(text))
    several hits, not one column + one group of the same name → ToolFailure listing internal names
unknown datasource_name → ToolFailure with the available datasources
no hit anywhere → ToolFailure "Unknown field 'X'." + similar captions (difflib)
return [(ds, elem), ...]
```

`_format_block`:
```
label = "Parameter " / "Set " / ""; head = f"{label}{caption} {name} in {_ds_label(ds)}"
direct = direct uses with role "use"; first line: f"{head}: used in {len(direct)} places" or f"No use found for {head}."
per kind, names with their places → group names by places tuple:
    sheets, dashboards, stories, datasources, actions: "rows, filter (2 sheets): P, Q"
    formula, bin, group, set, parameter, field: "formulas: Net2"; workbook: "filter (workbook)"
"Also reached through formulas: sheet N2 (Net2)" (sheets and dashboards not listed as direct)
"Also stored for it: default sort, number format on P" (role describes; " on <name>" for sheets)
"Organised in: folder X, hierarchy Y"
```
The reply joins the blocks with a blank line.

## DATA

The reply is plain text, e.g.

```
Net [Calculation_Net] in demo: used in 6 places
rows, filter (2 sheets): P, Q
Measure Values (as is) (1 sheet): MV
formulas: Net2
Also reached through formulas: sheet N2 (Net2)
Also stored for it: default sort, number format on P
```

## TESTS

`tests/tools/test_field_dependencies.py`:

- The sample: Amount is used on "Sheet 1" through Measure Values.
- Grouped reply, the issue's example: field Net on rows and in a filter of sheets P and
  Q, through Measure Values (as is) on sheet MV, and in the formula Net2. The first line
  reads `Net [Calculation_Net] in demo: used in 6 places`; P and Q share the one line
  `rows, filter (2 sheets): P, Q`; MV gets its own line
  `Measure Values (as is) (1 sheet): MV` and Net2 its own line `formulas: Net2`.
- "Order" (formula `1`) and "Weekday" (`DATENAME('weekday', [Order Date])`): no use of
  Order.
- `[Region]` and `Region` find the same uses; `Parameter 1` and `[Parameter 1]` too.
- Unknown field → `ToolFailure` with similar names (replaces
  `test_field_without_references_is_a_normal_reply`).
- `datasource_name` keeps one block; an unknown one is an error.
- Same name in two datasources → two blocks.
- Two fields with the same caption in one datasource → error naming both internal names.
- Field and parameter with the same name → two blocks, `Parameter` labelled; field and
  set with the same internal name → two blocks, `Set` labelled.
- `No use found for … in ….`; the describes and organised lines; the indirect line
  leaves out sheets already listed.
- Keep the sort, encoding, action, group, copies and missing-workbook cases, with
  assertions on the new reply.

`tests/tools/test_action_listing.py`: `_action_refs` and its two tests assert the action
names in the new reply.

Slow or integration tests: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
