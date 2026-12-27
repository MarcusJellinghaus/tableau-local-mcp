# Step 7 — `tableau_add_annotation` places the note

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_7.md`)
for issue #191 (decision 1). Write the tests first, then the code. The corners come from
`annotation_xml._add_corners` (step 6).

## WHERE

- `src/tableau_local_mcp/tools/annotations.py`
- `README.md` (the line about `tableau_add_annotation`)
- `tests/describe_samples.py` (`build_annotation_sample`)

## WHAT

`AddAnnotationInput` gets:

```python
rows_position: list[str | float] | None = Field(
    default=None,
    description=(
        "Where the note sits on Rows, from top to bottom: one or two values of the "
        "text field there, or two numbers of its measure axis (larger at the top). "
        "Needed when Rows holds a field."
    ),
)
cols_position: list[str | float] | None = Field(
    default=None,
    description=(
        "Where the note sits on Columns, from left to right: one or two values of the "
        "text field there, or two numbers of its measure axis. Needed when Columns "
        "holds a field."
    ),
)
```

`x` / `y` descriptions: "Text position inside the note's box, 0.0–1.0, default 0.5".

## HOW

- In `tableau_add_annotation`, after `_add_formatted_text` and before the `<text>`
  element: `shows_value = _add_corners(anno, table, params.rows_position,
  params.cols_position)`. All checks of `_add_corners` run before `_store_workbook`, and
  the tree is a deep copy, so a refusal changes nothing.
- Element order in `<annotation>`: `formatted-text`, `top-left`, `bottom-right`, `text`
  (schema `AnnotationSpecification-G`).
- Reply: `"Added annotation on '<sheet>'."` plus, when `shows_value`,
  `"It shows only where those values are on the sheet."`
- Tool description: say the note is tied to Rows/Columns values via `rows_position` and
  `cols_position`. Shorten the docstring's free text and other descriptions to stay under
  `TOOL_LIST_LIMIT`.
- `README.md`: the `tableau_add_annotation` line mentions the position.

## ALGORITHM

```
anno = SubElement(annotations, "annotation", class="area", id=…)
_add_formatted_text(anno, text, font_size, font_color)
shows_value = _add_corners(anno, table, rows_position, cols_position)
SubElement(anno, "text", x=…, y=…)
reply with the extra sentence when shows_value
```

## DATA

The annotation on `Sheet 1` of the `workbook` fixture in `tests/tools/test_annotations.py`
(Amount on Rows, Region on Columns) with `rows_position=[200, 100]` and
`cols_position=["East"]`:
`<annotation class='area' id='0'><formatted-text>…</formatted-text><top-left>…</top-left><bottom-right>…</bottom-right><text x='0.5' y='0.5' /></annotation>`,
where `top-left` has `<x-coord cell-offset='0'>` with bucket `"East"` and
`<y-coord axis-value='200.0'>` with `<axis>[federated.sales].[sum:Amount:qk]</axis>`, and
`bottom-right` has `<x-coord cell-offset='1'>` with bucket `"East"` and
`<y-coord axis-value='100.0'>`.

Shelves of the fixtures the tests use (step 6 refuses a shelf with a field but no
position, so every call gives a position for each non-empty shelf):

| Fixture | Rows | Columns | Positions in every call |
|---|---|---|---|
| `workbook` in `tests/tools/test_annotations.py` | `sum:Amount:qk` | `none:Region:nk` | `rows_position=[200, 100]`, `cols_position=["East"]` (two Regions: `["East", "West"]`) |
| schema-case base workbook (`tests/schema_cases/schema_case.py`, used by `cases_annotations.py` and `reply_cases_format.py`) | `none:Region:nk` | `sum:Amount:qk` | `rows_position=["East"]`, `cols_position=[100, 200]` |
| demo.twbx `Sheet 1` (`build_annotation_sample`) | `none:Product:nk` | empty | `rows_position=["Doohickey"]`, no `cols_position` |

## TESTS

- `tests/tools/test_annotations.py` (`workbook` fixture: Amount on Rows, Region on
  Columns): the exact corners for `rows_position=[200, 100]` with
  `cols_position=["East"]` (as in DATA) and with `cols_position=["East", "West"]`
  (top-left bucket `"East"` offset 0, bottom-right bucket `"West"` offset 1); a call
  without `cols_position` is refused, names Columns and Region, and changes nothing; a
  call without `rows_position` is refused, names Rows and Amount; a sheet without fields
  needs no position; the reply sentence; existing annotation tests get both
  `rows_position=[200, 100]` and `cols_position=["East"]`.
- `tests/describe_samples.py`: `build_annotation_sample` (demo.twbx Sheet 1: Product on
  Rows, Columns empty) passes `rows_position=["Doohickey"]` and no `cols_position`;
  `tests/describe/test_describe_markdown.py` keeps passing (adjust only if its expected
  output names the corners).
- `tests/schema_cases/cases_annotations.py`: `_ADD_ANNOTATION` (schema-case Sheet 1:
  Region on Rows, `sum:Amount:qk` on Columns) gets `rows_position=["East"]` and
  `cols_position=[100, 200]`; every `add_annotation-*` case and the setup of
  `remove_annotation-only` use `_ADD_ANNOTATION`, so they all get both; xpaths on
  `top-left/visual-coordinate/y-coord/node-reference` and
  `top-left/visual-coordinate/x-coord[@axis-value]`.
- `tests/schema_cases/reply_cases_format.py`: `_ANNOTATION_PEAK` gets
  `rows_position=["East"]` and `cols_position=[100, 200]`; `add_annotation-short`
  expects the new sentence. This also keeps `remove_annotation-count` and
  `remove_annotation-one` working, which use `_ANNOTATION_PEAK` as setup.
- Snapshots: `tests/tool_snapshot.json`, `tests/description_snapshot.json`,
  `tests/reply_snapshot.json` (`add_annotation-*`).
- Slow/integration tests exercising this step: `tests/schema_cases/`,
  `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
