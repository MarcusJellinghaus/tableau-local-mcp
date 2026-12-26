# Step 6: Worksheets

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 6
only: the new replies of the worksheet tools, with the mark type note and the datasource note.
One commit.

## WHERE

- `src/tableau_local_mcp/replies.py`: new `_mark_note`
- `src/tableau_local_mcp/worksheet_xml.py`: new `_datasource_note`
- `docs/architecture/architecture.md`: `_mark_note` in the `replies.py` line, `_datasource_note`
  in the `worksheet_xml.py` line
- `src/tableau_local_mcp/tools/worksheets_create.py`: `tableau_create_worksheet`, `tableau_duplicate_worksheet`
- `src/tableau_local_mcp/tools/worksheets_combo.py`: `tableau_create_combo_chart`
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `tableau_modify_worksheet`,
  `tableau_reorder_shelves`, `tableau_swap_rows_cols`, `tableau_set_mark_type`
- `src/tableau_local_mcp/tools/worksheets_manage.py`: `tableau_set_worksheet_title`, `tableau_set_worksheet_size`
- `tests/schema_cases/reply_cases_worksheets.py` (new), registered in `test_reply_snapshot.py`
- `tests/test_worksheet_xml.py`: tests of `_datasource_note`
- Tests asserting these replies: `tests/tools/test_worksheets_create.py`, `test_worksheets_combo.py`,
  `test_worksheets_modify.py`, `test_worksheets_manage.py`, `test_titles_and_texts.py` (599 lines:
  only shrink it), `test_sheet_names.py` and others found by a search for the tool names

## WHAT

```python
# replies.py
def _mark_note(given: str, written: str) -> str:
    """"Mark type: <given> (written as <written>)." when the names differ by more than
    spaces and case; "" otherwise."""

# worksheet_xml.py
def _datasource_note(root: etree._Element, given: str | None, ds: etree._Element) -> str:
    """"Datasource: '<label>'." when no datasource was given and the workbook has several
    (Parameters not counted); "" otherwise."""
```

| Tool | Reply | Notes that stay |
|---|---|---|
| `create_worksheet` | `Created worksheet 'New'.` | "measure_filter replaced …", mark type note. "Hidden: the sheet has no tab of its own" is dropped |
| `create_combo_chart` | `Created worksheet 'Combo'.` | mark type note |
| `duplicate_worksheet` | `Created worksheet 'Copy'.` | the hidden note is dropped |
| `modify_worksheet` | `Modified worksheet 'Sheet 2'.` | mark type note, "visible nowhere" note, hidden-title notes (#134, #138), datasource note when it adds fields |
| `set_mark_type` | `Set mark type of 'Sheet 2'.` | mark type note |
| `set_worksheet_title` | `Set title of 'Sheet 2'.` | hidden-title notes (#134, #138) |
| `reorder_shelves` | `Reordered shelves of 'Sheet 1'.` | none |
| `swap_rows_cols` | `Swapped rows and columns of 'Sheet 1'.` | none |
| `set_worksheet_size` | `Set size of 'Sheet 1'.` | `No change: …` when it returns without storing |

## HOW

- The mark type note: `_mark_note(given, written)` from `replies.py`, where `given` is the mark
  type the caller sent and `written` the `<mark class>` the tool wrote. Today's note is replaced.
- The datasource note: `_datasource_note(root, params.datasource_name, ds)` with the datasource
  the tool used; label through `xml_helpers._ds_label`. `modify_worksheet` passes it into its
  reply only when the call adds fields; a call that adds none gets no datasource note. Probe
  first that `modify_worksheet` picks a datasource itself when `datasource_name` is left out and
  the workbook has several.
- Notes stay full sentences.

## ALGORITHM

```
_mark_note:
  same = given.replace(" ", "").casefold() == written.replace(" ", "").casefold()
  return "" if same else f"Mark type: {given} (written as {written})."

_datasource_note:
  if given is not None: return ""
  others = [d for d in root.findall("./datasources/datasource") if d.get("name") != "Parameters"]
  return f"Datasource: '{_ds_label(ds)}'." if len(others) > 1 else ""
```

## DATA

`str`.

## TESTS

- `tests/test_replies.py`: `_mark_note`. Map → Multipolygon and Density → Heatmap give a note;
  names that differ only in spaces or case don't (e.g. "circle" → "Circle").
- `tests/test_worksheet_xml.py`: `_datasource_note` gives `""` with a given name, `""` with one
  datasource plus Parameters, and the note with two datasources.
- `tests/schema_cases/reply_cases_worksheets.py`, with `ReplyCase`s for:
  - "measure_filter replaced";
  - the mark type note on Density, in `create_worksheet` and `create_combo_chart`;
  - no mark type note on Bar;
  - no hidden note on `create_worksheet` with `hidden=true`;
  - the "visible nowhere" note;
  - a hidden-title note;
  - the datasource note of `modify_worksheet` in a workbook with two datasources (`prepare`);
  - no datasource note (`absent=("Datasource:",)`) for a `modify_worksheet` call on a workbook
    with two datasources that adds no fields;
  - the `set_worksheet_size` no-change call;
  - a created worksheet's name, with a `then` that uses it (e.g. `tableau_set_mark_type`).
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
