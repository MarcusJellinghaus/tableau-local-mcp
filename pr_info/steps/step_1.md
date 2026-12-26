# Step 1: force mark type Text for measure_filter

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step
(`pr_info/steps/step_1.md`) test-first: change and add the tests below, see
them fail, then change `worksheets_create.py` until they pass. Keep the change
minimal. One commit for the whole step.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py`
  - `CreateWorksheetInput.measure_filter` (field description)
  - `tableau_create_worksheet` (the `if measure_filter_refs:` branch)
- `tests/tools/test_worksheets_create.py`
- `tests/test_round_trips.py`

## WHAT

No new functions; signatures stay the same:

- `async def tableau_create_worksheet(params: CreateWorksheetInput) -> str`
- new test:
  `def test_measure_filter_writes_text_mark(sheet_workbook: Callable[..., Path], mark_args: dict[str, str], note: bool) -> None`

## HOW

- **Field description of `measure_filter`:** end with "…Text = Measure Values,
  and forces mark type Text." instead of "…forces mark type Square."
- **Remove** `mark_type_passed = "mark_type" in params.model_fields_set`. The
  comment above it ("Read before the overrides below …") stays for
  `label_passed`.
- **Code comment** at the forced mark says why: a `Square` mark draws a square
  over each cell's number; `Automatic` could make Tableau draw bars.
- Precondition: `_mark_class("Text")` returns `"Text"` in
  `tableau_local_mcp/worksheet_xml.py`. If it does not, write one line to
  `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
mark_class = _mark_class(params.mark_type)         # unchanged; unknown name -> ToolFailure
if measure_filter_refs:
    # Text, not Square: Square draws over the numbers; Automatic could draw bars
    if mark_class not in ("Automatic", "Text"):
        notes.append(f"measure_filter replaced mark type '{params.mark_type}' with Text")
    mark_class = "Text"
    ...                                             # rest of the branch unchanged
```

## DATA

- Written XML: `table/panes/pane/mark[@class='Text']` for every `measure_filter` sheet.
- Reply: `**Mark type:** Text`; with a replaced mark type also
  `**Note:** measure_filter replaced mark type '<name>' with Text`, where
  `<name>` is the string the caller passed.

## TESTS

- `tests/tools/test_worksheets_create.py`
  - `test_measure_filter_notes_are_a_normal_reply`: expect
    `"**Note:** measure_filter replaced mark type 'Bar' with Text"`.
  - new `test_measure_filter_writes_text_mark`, parametrised, using the
    existing helpers `_create(path, rows=[], measure_filter=["Amount"], **mark_args)`
    and `_new_pane(path)`:

    | id | `mark_args` | note |
    |---|---|---|
    | `not_passed` | `{}` | no |
    | `automatic` | `{"mark_type": "Automatic"}` | no |
    | `text` | `{"mark_type": "Text"}` | no |
    | `square` | `{"mark_type": "Square"}` | yes |
    | `bar` | `{"mark_type": "Bar"}` | yes |

    Every case asserts `pane.find("mark").get("class") == "Text"` and
    `"**Mark type:** Text"` in the reply. Cases with `note` assert that
    `f"**Note:** measure_filter replaced mark type '{mark_args['mark_type']}' with Text"`
    is in the reply; the others assert that `"replaced mark type"` is not.
- `tests/test_round_trips.py`
  - `test_create_worksheet_measure_filter_round_trip`: expect mark class
    `"Text"` and `"**Mark type:** Text"` in the reply; the
    `"replaced mark type 'Bar'"` assertion stays.
- Slow or integration tests: none.
