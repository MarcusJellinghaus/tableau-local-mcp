# Step 1 — Read field mappings whose source reference contains `&`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> Implement this step with TDD. First add the two tests below to
> `tests/tools/test_action_listing.py` and confirm that the cases with `&` in a source
> fail on the current code. Then change the split in `_link_mappings` in
> `src/tableau_local_mcp/action_describe.py` as described and make all tests and
> checks pass. Do not touch `_mapping_expression`, `action_xml.py` or
> `tests/tools/test_actions.py`. Make exactly one commit for this step.

## WHERE

- `src/tableau_local_mcp/action_describe.py`: function `_link_mappings`
- `tests/tools/test_action_listing.py`: two new tests at the end of the file

## WHAT

The signature is unchanged:

```python
def _link_mappings(action: etree._Element) -> list[tuple[str, str]]: ...
```

New tests:

```python
def test_mappings_with_ampersand_read_back_as_written(
    first: tuple[str, str], second: list[tuple[str, str]]
) -> None: ...

@TOOLS
def test_filter_mapping_with_ampersand_is_shown(action_workbook: Path, tool: Tool) -> None: ...
```

## HOW

- `action_describe.py`: add `import re`. Leave the other imports as they are.
- `test_action_listing.py`: add these imports:
  - `from tableau_local_mcp.action_describe import _link_mappings`
  - `from tableau_local_mcp.action_xml import _mapping_expression`
  - `_insert_in_ds_order` is already imported from `xml_helpers`.
- Reuse the existing helpers `TOOLS`, `Tool`, `_add` and `_datasource`. Add no new fixture or helper.

## ALGORITHM

`_link_mappings`: only the loop header changes.

```
link = action.find("link"); expression = its "expression" or ""
if not tsl: or no "?": return []
for part in re.split(r"(?<=>)&(?=[^<>]*~s0=<)", expression.split("?", 1)[1]):
    target, _, rest = part.partition("~s0=")
    append((rest.removeprefix("<").removesuffix("~na>"), unquote(target)))
return pairs
```

Add one sentence to the docstring, for example: "An `&` separates two mappings
only between the `>` that ends one and the next `<target>~s0=<`, because the source is
written raw and may itself contain `&`; the source is therefore not percent-decoded
either." Keep the existing sentences.

## DATA

The return value is unchanged: a list of `(source ref, target ref)` pairs in written
order, or `[]` when the action has no `tsl:` link.

## TESTS

File: `tests/tools/test_action_listing.py`

1. **Round trip** (unit, no workbook). Two stacked `pytest.mark.parametrize`:
   - `first` (with ids):
     - `source`: `("[ds].[none:R&D:nk]", "[ds].[none:Region:nk]")`
     - `target`: `("[ds].[none:Region:nk]", "[ds].[none:P&L:nk]")`
     - `both`: `("[ds].[none:R&D:nk]", "[ds].[none:P&L:nk]")`
     - `datasource`: `("[R&D].[none:R:nk]", "[R&D].[none:Area:nk]")`
     - `fake_end`: `("x~na>&y", "[ds].[none:Area:nk]")`
   - `second` (ids `alone`, `followed`): `[]` and `[("[ds].[none:Region:nk]", "[ds].[none:Area:nk]")]`

   Body:
   ```python
   pairs = [first, *second]
   action = etree.Element("action")
   etree.SubElement(action, "link", expression=_mapping_expression("Dash", pairs))
   assert _link_mappings(action) == pairs
   ```
   Before the fix, only the `target` cases are expected to pass.

2. **Both listing tools** (`@TOOLS`, fixture `action_workbook`):
   - Create a column with `_insert_in_ds_order(_datasource(action_workbook, "federated.sales"), "column")`.
   - Set its attributes: `caption="R&D"`, `datatype="string"`, `name="[R&D]"`,
     `role="dimension"`, `type="nominal"`. The `&` must be in the internal `name`.
   - Call `_add(action_workbook, field_mappings={"R&D": "Region"})`.
   - Assert that `tool.mappings.format("[federated.sales].[none:R&D:nk]", "[federated.sales].[none:Region:nk]")`
     is in the reply of `tool.run(action_workbook)`.
   - Assert that `"~na>"` is not in the reply, so no broken half is shown.

If the link expression written by `_add` does not contain the source
`[federated.sales].[none:R&D:nk]`, write one line to `pr_info/.blocked.txt` and stop.

Slow or integration tests: none.
