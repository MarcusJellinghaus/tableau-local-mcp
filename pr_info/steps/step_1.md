# Step 1 — Pie angle (`<wedge-size>`)

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
for issue #191. Write the tests first, then the code. Keep the change minimal.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — new allow-list `_AGGREGATIONS` and helper
  `_is_aggregated_ref` (a lower layer than `worksheet_xml`, so step 6's
  `annotation_xml` can use the same list)
- `src/tableau_local_mcp/worksheet_xml.py` — new helper `_pie_without_angle`
- `src/tableau_local_mcp/tools/encodings.py` — encoding type `angle`
- `src/tableau_local_mcp/tools/worksheets_create.py` — Pie `size` written as angle
- `src/tableau_local_mcp/tools/worksheets_modify.py` — note when a Pie has no angle
- `README.md` — the list of encoding types

## WHAT

```python
# xml_helpers.py
# Prefixes of aggregated column instances; date truncations (tdy, tyr, …) are not in it
_AGGREGATIONS = frozenset({"sum", "avg", "min", "max", "cnt", "ctd", "med", "usr", "attr"})

def _is_aggregated_ref(ref: str) -> bool:
    """Whether a column-instance ref is aggregated: its prefix is in _AGGREGATIONS, or it
    is a table calculation over such an aggregation (more than three colon parts, the
    second in _AGGREGATIONS), and it has a 'qk' part."""

# worksheet_xml.py
def _pie_without_angle(table: etree._Element) -> bool:
    """Whether the table's mark is Pie and no pane has a <wedge-size> encoding."""
```

`encodings.py`: `_ENCODING_TAGS["angle"] = "wedge-size"` (one field, not repeatable).

## HOW

- `tableau_add_encoding`: for `angle`, after the field has been resolved (and the
  `aggregation` override applied), call `_is_aggregated_ref(ref)`. If False, refuse:
  `"Angle needs an aggregated measure; '<field>' is a dimension."` Nothing changes.
- `tableau_remove_encoding`: finds `wedge-size` through `_ENCODING_TAGS`; no other change.
- `tableau_create_worksheet`: **after** the `measure_filter` block (that block can force
  the mark Text), when `mark_class == "Pie"` and the `size` ref passes
  `_is_aggregated_ref`, write `<wedge-size column=…>` instead of `<size>`, and add the
  note `"Pie: size '<size>' is the angle."` A dimension stays `<size>`. The aggregation
  decides, not the column's role, so `cnt:`/`ctd:` of a dimension become the angle.
- `tableau_set_mark_type` and `tableau_modify_worksheet` (mark type Pie): convert
  nothing; when `_pie_without_angle(table)` add the note
  `"The pie has no angle; add one with tableau_add_encoding (type 'angle')."`
- `tableau_create_combo_chart`: unchanged (decision from the final round 5).
- Descriptions: `encoding_type` of both encoding tools and the tool descriptions list
  `angle` ("Angle: a pie's slices"); `size` in `tableau_create_worksheet` says a measure
  becomes the angle on a Pie. Shorten the existing texts so the tool list stays under
  `TOOL_LIST_LIMIT`.
- `README.md`: add `angle` to the encoding types.

## ALGORITHM

```
inst = ref.rsplit("].[", 1)[-1].strip("[]")
parts = inst.split(":")
if len(parts) < 3 or "qk" not in parts[2:]:
    return False
return parts[0] in _AGGREGATIONS or (len(parts) > 3 and parts[1] in _AGGREGATIONS)
# create_worksheet, after measure_filter:
tag = "wedge-size" if mark_class == "Pie" and _is_aggregated_ref(size_ref) else "size"
```

## DATA

- `_is_aggregated_ref`: `bool` (`[ds].[sum:Amount:qk]`, `[ds].[pcto:sum:Amount:qk:2]` →
  True; `[ds].[none:Product:nk]`, `[ds].[Multiple Values]`, `[ds].[tdy:Date:qk]` → False).
- Replies: one extra note line as above; otherwise unchanged.

## TESTS

- `tests/test_xml_helpers.py`: parametrized `_is_aggregated_ref` (sum, cnt, ctd, usr,
  `pcto:sum:Amount:qk:2` → True; none, `[Multiple Values]`, `[:Measure Names]`,
  continuous dates `tdy:Date:qk` and `tyr:Date:qk` → False).
- `tests/test_worksheet_xml.py`: `_pie_without_angle`.
- `tests/tools/test_encodings.py`: `angle` writes exactly one `<wedge-size column=…>`
  in the pane's `<encodings>` and no `<size>`; `angle` with a dimension is refused and
  changes nothing; `angle` with a continuous date (date dimension) is refused and
  writes no `<wedge-size>`; `tableau_remove_encoding` with `angle` removes `<wedge-size>`.
- `tests/tools/test_worksheets_create.py`: Pie with `size='Amount'` → `<wedge-size>`
  and the note; Pie with `size` a dimension → `<size>`; Pie with `size` a continuous
  date → `<size>`, no `<wedge-size>`; Pie with a count of a dimension → `<wedge-size>`;
  `measure_filter` with mark Pie → mark Text and `<size>`.
- `tests/tools/test_worksheets_modify.py`: both `tableau_set_mark_type` and
  `tableau_modify_worksheet` (mark type Pie) on a sheet without an angle → note naming
  `tableau_add_encoding`; both on a sheet with a `<wedge-size>` → no note (parametrized
  over the two tools).
- `tests/schema_cases/cases_marks.py`: one case `add_encoding-angle` (xpath
  `//pane/encodings/wedge-size[@column]`), with its reply in the reply snapshot.
- Snapshots: `tests/tool_snapshot.json`, `tests/description_snapshot.json`,
  `tests/reply_snapshot.json` (see summary).
- Slow/integration tests exercising this step: `tests/schema_cases/`,
  `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
