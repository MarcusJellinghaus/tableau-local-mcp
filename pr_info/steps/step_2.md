# Step 2 — Correct Measure Names grid XML (bugs 1, 2, 3, 6, 7)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only (step 1 is done). Write the test first, confirm that it fails, then change `server.py`. Change nothing outside `tableau_create_worksheet` and `tests/test_round_trips.py`. Leave the tool docstring and the `CreateWorksheetInput` field descriptions unchanged. `server.py` is over 9,000 lines: read it by line range, never whole. Make one commit for this step.

## WHERE

`server.py`, `tableau_create_worksheet`:
- the `if measure_filter_refs:` block left by step 1;
- the old filter block under `# Add the explicit Filter block for Measure Names if requested`, after `<cols>`, which is deleted.

`tests/test_round_trips.py`: a new function.

## WHAT

- No new functions.
- New test: `test_create_worksheet_measure_filter_round_trip(rich_twb_path: Path) -> None`.

## HOW

- The filter is created with `etree.SubElement(view, "filter")` inside the existing block.
- `view` already exists there. `<aggregation>` is appended later, so the filter comes before it.
- The `user:op` attribute keeps its namespace: `etree.QName("http://www.tableausoftware.com/xml/user", "op")`. Move the local `NS_USER` line along with the block.

## ALGORITHM

```
if measure_filter_refs:
    params.mark_type = "Square"
    (add [:Measure Names] to cols as before)
    synthetic entries as before, but internal_name ":Measure Names" / "Multiple Values"
    params.label = "[Multiple Values]"
    mn = resolved["[:Measure Names]"]
    filter = SubElement(view, "filter", class="categorical", column=mn["qualified_ref"])
    union groupfilter (function="union", user:op="manual")
    for ref in measure_filter_refs:
        member groupfilter: function="member", level=mn["qualified_name"], member=f'"{ref}"'
```

Delete the old filter block after `<cols>` and its stale `&quot;` comment.

## DATA

The saved worksheet contains:

```xml
<table>
  <view>
    <datasources>…</datasources>
    <datasource-dependencies>…
      <column-instance column="[:Measure Names]" name="[:Measure Names]" …/>
      <column-instance column="[Multiple Values]" name="[Multiple Values]" …/>
    </datasource-dependencies>
    <filter class="categorical" column="[federated.sales].[:Measure Names]">
      <groupfilter function="union" user:op="manual">
        <groupfilter function="member" level="[:Measure Names]" member='"[federated.sales].[sum:Amount:qk]"'/>
      </groupfilter>
    </filter>
    <aggregation value="true"/>
  </view>
  …
  <panes><pane>…<mark class="Square"/>…</pane></panes>
```

The reply's `**Mark type:**` line reads `Square`.

## TESTS

`tests/test_round_trips.py::test_create_worksheet_measure_filter_round_trip`:

- **Call and save.**
  - `original = rich_twb_path.read_bytes()`.
  - Call `tableau_create_worksheet` with `worksheet_name="Grid"`, `measure_filter=["Amount"]`, `label="Region"` and `mark_type="Bar"`. Keep the reply.
  - Call `_save(rich_twb_path, original)` once. Backup names have one-second resolution, so there is only one save.
- **Reload.** `raw = rich_twb_path.read_bytes()`, then find `ws` (the worksheet named `Grid`) with lxml.
- **Assertions.** Use explicit paths, never `.//filter`:
  - `b"&amp;quot;" not in raw`;
  - `ws.find("table/view/filter[@column='[federated.sales].[:Measure Names]']")` exists, and `ws.find("table/filter")` is None;
  - in `list(view)`, the filter's index is lower than `<aggregation>`'s;
  - the member groupfilter's `member` equals `'"[federated.sales].[sum:Amount:qk]"'`, and its `level` equals `"[:Measure Names]"`;
  - no `table/view/datasource-dependencies/column-instance/@column` contains `"[["`;
  - `table/panes/pane/mark/@class == "Square"`;
  - `table/panes/pane/encodings/text/@column` ends with `"[Multiple Values]"`;
  - `"**Mark type:** Square"` is in the reply;
  - `"[:Measure Names]"` is in the text of `table/cols`.

Slow or integration tests: none.
