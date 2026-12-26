# Step 3: worksheet create tools use the shared name check

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`):
make `tableau_create_worksheet`, `tableau_create_combo_chart` and
`tableau_duplicate_worksheet` use `_check_sheet_name` (added in step 1), tests first.
Create `tests/tools/test_sheet_names.py` with the clash workbook that later steps reuse.
One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py` — `tableau_create_worksheet`,
  `tableau_duplicate_worksheet`
- `src/tableau_local_mcp/tools/worksheets_combo.py` — `tableau_create_combo_chart`
- `tests/tools/test_sheet_names.py` — new

## WHAT

- Each tool replaces its own "already exists" check (`root.findall(".//worksheet")`)
  with the shared check and writes the returned name:
  ```python
  try:
      name = _check_sheet_name(root, params.worksheet_name)  # duplicate: params.new_name
  except ValueError as e:
      return f"Error: {e}"
  ```
- `name` replaces `params.worksheet_name` / `params.new_name` everywhere after the check:
  the `<worksheet name>`, the window (`_worksheet_window` or the copied window) and the
  reply.
- The `except ValueError` must sit right around the call: the tools' generic
  `except Exception` would turn it into `Error creating worksheet: ValueError: ...`.
- `tableau_duplicate_worksheet` keeps its `source_worksheet` lookup and its
  class-aware source-window lookup unchanged.

## HOW

Import `_check_sheet_name` from `tableau_local_mcp.xml_helpers` in both modules.

## ALGORITHM

```
root = tree.getroot()
name = _check_sheet_name(root, <new name>)   # ValueError -> "Error: ..."
... build the worksheet / copy with name ...
_worksheet_window(root, name, ...) or new_win.set("name", name)
reply uses name
```

## DATA

Error replies: `Error: A worksheet named 'Sheet 1' already exists.`,
`Error: A dashboard named 'D' already exists.`, `Error: A story named 'S' already exists.`,
`Error: A name can't be blank.` (duplicate only; create and combo refuse a blank name in
their model, since they strip and require `min_length=1`).

## TESTS

New `tests/tools/test_sheet_names.py`:

- Module constant `CLASH_TWB`: a 26.3 workbook written with the `write_twb` fixture
  (datasource as in `tests/conftest.py` `SCHEMA_TWB`):
  - worksheets "Sheet 1" and "Sheet 2";
  - dashboards "Sheet 1" and "Dash", each with one zone `name='Sheet 2'`;
  - story `<dashboard name='Story 1' type='storyboard'>`;
  - windows: `class='worksheet'` for "Sheet 1" (with `<cards>`) and "Sheet 2";
    `class='dashboard'` for "Sheet 1" and "Dash" (each with viewpoint "Sheet 2") and
    "Story 1";
  - each sheet and window has its own `simple-id`.
- Fixture `clash_workbook`, parametrized over both orders of the two "Sheet 1" windows
  (`worksheet-first`, `dashboard-first`).
- A helper `_windows(path) -> list[tuple[str | None, str | None]]` returning
  `(class, name)` of the cached tree's windows, for direct comparison (the schema check
  only finds exact duplicates).
- Parametrized name-check test for the three tools: `"sheet 2"` →
  `A worksheet named 'Sheet 2' already exists.`, `"DASH"` →
  `A dashboard named 'Dash' already exists.`, `"story 1"` →
  `A story named 'Story 1' already exists.`; the cached workbook is unchanged after each
  refusal.
- Outer spaces: `" New "` → the worksheet and its window are called `"New"`.
- Blank name: `"   "` → the reply starts with `Error` or the model raises
  `ValidationError`; the test accepts both.
- Duplicate regression test on `clash_workbook` (both orders): duplicate "Sheet 1" to
  "Copy" → the copied window has `class='worksheet'` and the cards of the worksheet's
  window; the dashboard window "Sheet 1" is unchanged.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py` (cases
`duplicate_worksheet`, `duplicate_worksheet-no_window` and the create cases) must still
pass.
