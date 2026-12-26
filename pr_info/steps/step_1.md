# Step 1: Rename a datasource together with all its references

See [summary.md](./summary.md) for the design. One commit: tests, implementation, schema
case and docs.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`, then implement step 1
> for issue #110. Write the tests in `tests/tools/test_workbook.py` first and check that
> they fail, then rewrite `tableau_set_datasource_caption` in
> `src/tableau_local_mcp/tools/workbook.py` exactly as below, then update the schema
> case, the tool description and the README line. Keep the input model and the shared
> `_find_datasource` helper unchanged. Run the project's checks, then commit once.

## Precondition

`_find_datasource(tree, datasource_name)` exists in `src/tableau_local_mcp/xml_helpers.py`,
raises `ValueError` for an unknown or ambiguous name, and lists the available datasources.
If it doesn't, write one line to `pr_info/.blocked.txt` and stop.

If #88 is merged first (a `ToolFailure` class exists in the package), raise `ToolFailure`
instead of `ValueError` and follow #88's error rules, rather than returning `Error: …` text.

## WHERE

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/workbook.py` | `tableau_set_datasource_caption`: body, docstring, `description=` |
| `tests/tools/test_workbook.py` | New tests. Module docstring: "Tests for the tools in tools/workbook.py." |
| `tests/schema_cases/cases_datasource.py` | XPath of case `set_datasource_caption-sales` |
| `README.md` | The `tableau_set_datasource_caption` line |

## WHAT

Signature unchanged:

```python
async def tableau_set_datasource_caption(params: SetDatasourceCaptionInput) -> str
```

`SetDatasourceCaptionInput` stays unchanged: no `min_length`, no `str_strip_whitespace`.
`tests/tool_snapshot.json` must not change.

Tool description: `"Rename a datasource (its caption) and update the references to it in sheets, dashboards and actions."`
README line: the same sentence.

## HOW

- Imports already present: `_find_datasource`, `_parse_workbook_for_edit`, `_store_workbook`.
- Every refusal raises `ValueError`. A single `except ValueError as e: return f"Error: {e}"`
  sits before the existing `except Exception` handler.
- All checks run before the first `set`, so a refusal leaves the cached workbook unchanged
  (`_store_workbook` is never reached).

## ALGORITHM

```
new = params.new_caption.strip(); refuse if empty; refuse if new.lower() == "parameters"
ds, old = _find_datasource(tree, params.datasource_name)        # raises: unknown / ambiguous
for other in root.findall("./datasources/datasource"), other is not ds:
    refuse if new.lower() in ((other.get("caption") or "").lower(), other.get("name", "").lower())
for elem in root.iterfind(".//datasources/datasource"):          # datasource itself + references
    if elem.get("name") == ds.get("name"): elem.set("caption", new); count += 1
_store_workbook(...); return one line with old, new, count - 1
```

Error texts (after `Error: `):

- `The new caption is empty.`
- `'Parameters' is reserved for the workbook's parameters.`
- `Datasource '<other caption or name>' already uses the name '<new>'.`
- unknown / ambiguous: the message from `_find_datasource`, unchanged.

## DATA

Success reply, one line:

```
Renamed datasource 'demo' → 'Sales', 5 references updated. Call tableau_save_workbook to persist.
```

`old` is the label `_find_datasource` returns (the caption, or the internal name when there is none).

## TESTS

`tests/tools/test_workbook.py`: one new XML constant `_RENAME_TWB`, using the existing
`write_twb` and `run_tool` fixtures. Read captions from the cache with
`_parse_workbook(str(path))`.

```xml
<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='demo' name='federated.demo'>
      <connection class='federated'><named-connections>
        <named-connection caption='demo' name='textscan.demo'>
          <connection class='textscan' filename='demo.csv' />
        </named-connection>
      </named-connections></connection>
    </datasource>
    <datasource caption='Costs' name='federated.costs'>
      <connection class='textscan' filename='costs.csv' />
    </datasource>
  </datasources>
  <shared-views>
    <shared-view name='federated.demo'>
      <datasources><datasource name='federated.demo' /></datasources>
    </shared-view>
  </shared-views>
  <actions>
    <datasources><datasource caption='demo' name='federated.demo' /></datasources>
  </actions>
  <worksheets>
    <worksheet name='Sheet 1'><table><view><datasources>
      <datasource caption='demo' name='federated.demo' />
      <datasource caption='Costs' name='federated.costs' />
    </datasources></view></table></worksheet>
    <worksheet name='Sheet 2'><table><view><datasources>
      <datasource caption='Old' name='federated.demo' />
    </datasources></view></table></worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'><datasources>
      <datasource caption='demo' name='federated.demo' />
    </datasources></dashboard>
  </dashboards>
</workbook>
```

The references of `federated.demo` are in Sheet 1, Sheet 2 (stale caption `Old`), the
dashboard, `<actions>` and the shared view (no caption): 5 in all. The workbook has no
`Parameters` datasource on purpose.

Helper: `_captions(path, name) -> list[str | None]`, the `caption` of every
`.//datasources/datasource[@name=name]` in the cached tree.

Tests:

1. **Calls 1 to 3 of the issue:**
   - "demo" → "Sales": the reply is one line containing `'demo'`, `'Sales'` and
     `5 references`. `_captions(…, "federated.demo")` is all `Sales` (6 entries).
   - "demo" → "Again": the reply starts with `Error`, says `not found` and lists `Sales`.
     The captions are unchanged.
   - "Sales" → `""`: an error, captions unchanged.
2. **Other datasource untouched:** after "demo" → "Sales", the captions of
   `federated.costs` are still all `Costs`.
3. **`<named-connection>` keeps its caption** `demo` after the rename.
4. **Refusals leave the cache unchanged** (parametrized; compare
   `etree.tostring(_parse_workbook(path))` before and after, reply starts with `Error`):
   unknown `Nope`; new caption `""`, `"   "`, `Parameters`, `parameters`, `costs`
   (another caption, other case), `FEDERATED.COSTS` (another internal name).
5. **Ambiguous caption:** in a variant, the top-level `federated.costs` also has the
   caption `demo` (replace `caption='Costs' name='federated.costs'>` once). Renaming
   "demo" is refused with the cache unchanged. Renaming `federated.costs` → `Costs 2` by
   its internal name succeeds.
6. **Same name again repairs:** "demo" → "demo" succeeds. All captions of
   `federated.demo` are `demo`, including Sheet 2's former `Old` and the shared view's
   missing one.
7. **Case change:** "demo" → "Demo" succeeds. `_captions(…, "federated.demo")` is all
   `Demo` (6 entries).
8. **New caption is stripped:** "demo" → `"  Sales  "` succeeds.
   `_captions(…, "federated.demo")` is all exactly `Sales` (6 entries), without the spaces.
9. **Other datasource without a caption:** in a variant, insert
   `<datasource hasconnection='false' inline='true' name='Parameters' version='18.1' />`
   (no caption) as the first child of the top-level `<datasources>`. "demo" → "Sales"
   succeeds (reply doesn't start with `Error`) and `_captions(…, "federated.demo")` is
   all `Sales` (6 entries).

`tests/schema_cases/cases_datasource.py`, case `set_datasource_caption-sales`, new XPath.
It must fail with the old code, where sheet references keep `Sales`:

```python
xpath=(
    "/workbook/datasources/datasource[@name='federated.sales'][@caption='Revenue']"
    "[not(//datasources/datasource[@name='federated.sales'][not(@caption='Revenue')])]"
),
```

Slow or integration tests that cover this step: `tests/schema_cases/test_schema_cases.py`
(schema check of the case above) and `tests/test_tool_snapshot.py` (the input schema
stays unchanged). Both run with the normal test suite; the project has no test markers.
