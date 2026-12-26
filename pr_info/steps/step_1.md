# Step 1: shared sheet name check `_check_sheet_name`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`):
add `_check_sheet_name` to `src/tableau_local_mcp/xml_helpers.py`, tests first. No tool
uses it yet. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — new function after `_find_datasource`
- `tests/test_xml_helpers.py` — new tests
- `docs/architecture/architecture.md` — the `xml_helpers.py` bullet also names
  "the sheet name check `_check_sheet_name`"

## WHAT

```python
def _check_sheet_name(
    root: etree._Element, name: str, own: etree._Element | None = None
) -> str:
    """Check a new worksheet, dashboard or story name against all sheets, ignoring case.

    Only direct children of <worksheets> and <dashboards> count: stories hold nested
    <worksheet> and <dashboard> elements. ``own`` (the sheet being renamed) is skipped,
    so a sheet keeps its own name in another case.

    Returns:
        The name without outer whitespace.

    Raises:
        ValueError: If the name is blank or another sheet has it.
    """
```

## HOW

Plain module function; no imports added (`etree` is already imported). Tools call it
inside `try/except ValueError as e: return f"Error: {e}"` (steps 3, 4, 6).

## ALGORITHM

```
clean = name.strip()
if not clean: raise ValueError("A name can't be blank.")
for elem in root.findall("./worksheets/worksheet") + root.findall("./dashboards/dashboard"):
    existing = elem.get("name", "")
    if elem is not own and existing and existing.lower() == clean.lower():
        kind = "worksheet" if elem.tag == "worksheet" else "story" if elem.get("type") == "storyboard" else "dashboard"
        raise ValueError(f"A {kind} named '{existing}' already exists.")
return clean
```

## DATA

- Returns the stripped name (`str`).
- Error texts: `A name can't be blank.`, `A worksheet named 'X' already exists.`,
  `A dashboard named 'X' already exists.`, `A story named 'X' already exists.` — `X`
  as spelled in the workbook.

## TESTS

`tests/test_xml_helpers.py`, on a small XML built with `etree.fromstring` (worksheet
"Sheet 1", a nameless `<worksheet />`, dashboard "Dash", story
`<dashboard name='Story 1' type='storyboard'>` holding a nested `<worksheet name='Nested'/>`):

- `" New "` → returns `"New"`
- `""` and `"   "` → `ValueError("A name can't be blank.")`
- `"SHEET 1"` → `A worksheet named 'Sheet 1' already exists.`
- `"dash"` → `A dashboard named 'Dash' already exists.`
- `" story 1 "` → `A story named 'Story 1' already exists.`
- `own=<the Sheet 1 element>` with `"SHEET 1"` → returns `"SHEET 1"`
- `"Nested"` → allowed (nested elements don't count)
- the nameless worksheet causes no error

Slow or integration tests: none.
