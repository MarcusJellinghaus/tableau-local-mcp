# Step 3 — `field_refs.py`: split off the datasource, own-datasource check, prefix check

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (table "Which datasource is allowed",
> section "Replies") and this file. Implement step 3 only: tests first, then the new
> module `field_refs.py`, the new import layer and the architecture doc. Move
> `_check_prefix` out of `worksheets_modify.py` (`move_symbol`) and adapt its two call
> sites to the new signature. No tool changes its behaviour in this step. One commit.

## WHERE

- `src/tableau_local_mcp/field_refs.py` (new): imports `xml_helpers` and `formula_text` only
  (`_ds_label` and `_ref_datasource` come from `xml_helpers`; no copy of the label logic)
- `src/tableau_local_mcp/tools/worksheets_modify.py`: imports `_check_prefix` from `field_refs`
- `.importlinter`: a new layer `field_refs` between
  `workbook_io | dashboard_xml | … | formula_fields` and `app | state | xml_helpers | …`
- `docs/architecture/architecture.md`: a `field_refs.py` bullet and the import-rule sentence
  (`dashboard_xml` and `formula_fields` may import `field_refs`; `field_refs` → `xml_helpers`, `formula_text`)
- `tests/test_field_refs.py` (new), `tests/two_datasources.py` (new)

## WHAT

```python
def _split_field_input(root: etree._Element, text: str, ds: etree._Element) -> tuple[etree._Element | None, str]: ...
def _other_ds_message(text: str, named: etree._Element, ds: etree._Element, ds_param: bool) -> str: ...
def _resolve_any_field(root: etree._Element, text: str, ds: etree._Element) -> tuple[etree._Element, dict[str, Any] | None]: ...
def _resolve_sheet_field(root: etree._Element, text: str, ds: etree._Element, *, ds_param: bool) -> dict[str, Any] | None: ...
def _check_prefix(field: str, prefix: str) -> None: ...   # moved; takes the prefix itself now
```

## ALGORITHM

```
_split_field_input:
    if _resolve_field_full(text, ds, name(ds)) is not None: return None, text   # exact match first
    split = _split_chain(text.strip());  if split is None: return None, text
    return _ref_datasource(root, split[0], text), split[1]    # raises "Unknown datasource [nope] in …."
_resolve_any_field:  named, part = split; target = named or ds; return target, _resolve_field_full(part, target, name(target))
_resolve_sheet_field:
    named, part = split;  if named is not None and named is not ds: raise ToolFailure(_other_ds_message(...))
    info = _resolve_field_full(part, ds, name(ds));  if info: _check_prefix(text, info["prefix"]);  return info
```

## DATA

- `_other_ds_message`: `"[Plan].[Amount] belongs to 'Plan', not 'Sales'."` plus
  `" Set datasource_name."` when `ds_param` and the named datasource isn't Parameters.
  The text is the input as given; a label comes from `xml_helpers._ds_label` (moved there
  in step 2): the caption, else the internal name.
- `_resolve_sheet_field` returns the info dict of `_resolve_field_full`, or None for an
  unknown field; the caller keeps its own not-found message.
- `[Parameters].[…]` gives the "belongs to" error, because Parameters is another
  datasource, and it ends at `belongs to 'Parameters', not 'Sales'.` even when
  `ds_param` is True: `_find_ws_datasource` leaves Parameters out, so setting
  `datasource_name` to it would fail.

## TESTS

`tests/two_datasources.py`: one workbook XML string, used by steps 3–9:
- `Sales` (`federated.a`): `Amount`, `Region`, `Size [cm]` (`[Size [cm]]]`), `Cost`
  (caption of `[Calculation_9]`), `[Cost]` with the caption `Unit Cost`,
  `Ratio: A.B`, and the date field `Due [x]` (`[Due [x]]]`);
- `Plan` (`federated.b`): `Amount`, `Target` (caption of `[Calculation_7]`);
- `Parameters` with `Parameter 1`;
- `Sheet 1` on Sales, `Sheet 2` on Plan, and `Blend` with a field of each datasource on
  Rows;
- dashboard `Dash` showing `Sheet 1` and `Sheet 2`, with windows.

`tests/test_field_refs.py`:
- `_split_field_input`:
  - plain, `sum:Amount:qk`, `[federated.a].[sum:Amount:qk]`;
  - the caption form `[Sales].[…]` → the Sales element;
  - `[federated.b].[Amount]`;
  - `[nope].[sum:Amount:qk]` → `Unknown datasource [nope] in [nope].[sum:Amount:qk].`;
  - the object-id name `[__tableau_internal_object_id__].[demo.csv_X]` as an exact field
    → `(None, text)`;
  - `[federated.a].[Size [cm]]]`.
- `_resolve_sheet_field`:
  - own datasource → same info as `sum:Amount:qk`;
  - another datasource → the exact message, with and without `ds_param`;
  - `[Parameters].[Parameter 1]` with `ds_param=True` → exactly
    `[Parameters].[Parameter 1] belongs to 'Parameters', not 'Sales'.`, with no
    `datasource_name` advice;
  - `foo:Amount:qk` → unknown prefix;
  - `pcto:sum:Amount:qk` → unknown prefix `pcto`;
  - an unknown field → None.
- `_resolve_any_field`: `[federated.b].[sum:Amount:qk]` from Sales → `(Plan element, info)`
  with `qualified_ref` `[federated.b].[sum:Amount:qk]`.

Existing reorder tests in `tests/tools/test_worksheets_modify.py` and
`tests/test_xml_helpers.py` keep passing.

Slow or integration tests: none.
