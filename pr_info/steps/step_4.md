# Step 4: removing a calculated field removes its colour `<map>`

> **LLM prompt:** Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`. Write the tests first, then the code. Run the project's checks; all pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/field_removal.py`: `_remove_with_copies`, right after the `_CLEANUP` loop

## WHAT

No new function. `_remove_with_copies` also collects the `<map>` elements of Measure Names colour entries whose bucket names the removed field.

## HOW

- `_CLEANUP` doesn't fit here: the reference sits in the bucket's text, in quotes, and the element to remove is the bucket's parent `<map>`.
- Look only at `<encoding attr='color'>` entries whose `field` ends with `[:Measure Names]`, so that values in the maps of dimension colours (`"East"`) are never read as field names.
- Use the existing `names_field(chain, own)` with `_own_datasource(root, encoding)`, so the rules on datasource and owner stay the same as for every other entry.
- The removed maps go into `targets`; the existing loop removes them. The `<encoding>` stays, even when it is empty.

## ALGORITHM

```
for bucket in root.iterfind(".//style-rule/encoding[@attr='color']/map/bucket"):
    map_elem = bucket.getparent(); enc = map_elem.getparent()
    if not enc.get("field", "").endswith("[:Measure Names]"): continue
    if names_field((bucket.text or "").strip('"'), _own_datasource(root, enc)):
        targets.append(map_elem)
```

## DATA

No change in replies.

## TESTS

- `tests/test_field_removal_cleanup.py`, following its existing pattern:
  - the datasource has a Measure Names colour entry with maps for Amount and for the calculated field Profit Ratio (`Calculation_1`), and no sheet uses Profit Ratio;
  - removing Profit Ratio removes only its map; the map of Amount and the entry stay;
  - the cleaned workbook is still schema-valid (add the sample to the existing schema-valid or "no reference is left" parametrisation, if it fits).
- If the removal is refused because the map counts as a use, write one line to `pr_info/.blocked.txt` and stop.
- Slow or integration tests: none.
