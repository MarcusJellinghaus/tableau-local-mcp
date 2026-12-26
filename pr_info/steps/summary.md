# Summary: short confirmations after a change, save reminder in the server instructions (#179)

## Goal

After a change, a tool replies with one short line: what changed and its name, then only what the
caller did not send and needs next (new ids, internal names, counts, side effects, warnings). No
reply reminds the caller to save. The server instructions carry that hint once per session.
The reading tools are not touched (#96).

The full target texts, "Stays" columns and Rules are in issue #179. Each step below repeats
the part it needs.

## Architectural / design changes

| Change | Where | Why |
|---|---|---|
| New core module `replies.py`: `_count`, `_also`, `_reply`, `_mark_note` | `src/tableau_local_mcp/replies.py`, layer `app \| state \| … \| sheet_refs \| replies` in `.importlinter` | One place for the reply form. Plain text helpers, so the module imports nothing from the package |
| `sheet_refs.py` keeps only the thumbnail helpers | `sheet_refs.py` | `_reply` / `_count` move to `replies.py` |
| Server instructions | `app.py`: `INSTRUCTIONS`, `TableauFastMCP("tableau_local_mcp", instructions=INSTRUCTIONS)` | The save reminder, project folder, closed workbook and entry tools are sent once per session instead of in every reply and description |
| `_datasource_note(root, given, ds)` | `worksheet_xml.py` | Names the datasource only when `datasource_name` was left out and the workbook has several. Four worksheet tools use it |
| New rule in "Rules" | `docs/architecture/architecture.md` | Contract for every changing tool's reply |
| `add_tool` and `_store_workbook` stay unchanged | `app.py`, `workbook_io.py` | They don't know whether something changed. Only the tool modules call `_reply` |

### Reply form

```python
_reply(head, *notes)   # non-empty parts joined with one space; each part is a full sentence
_reply("Added bin 'Amount (bin)'.")
_reply("Created worksheet 'New'.", _mark_note("Density", "Heatmap"))
# -> "Created worksheet 'New'. Mark type: Density (written as Heatmap)."
```

The two zone-list tools (`create_dashboard`, `build_layout_tree`) put the head first, the zone
lines below it, then `_reply("", *notes)` on the last line.

A call that changed nothing replies `No change: <reason>.` and doesn't raise (architecture rule:
"a reply that reports the requested state already in place is not an error").

### Test infrastructure

- `tests/reply_snapshot.json`: the reply of every case in `tests/schema_cases` plus every
  `ReplyCase`, keyed by case id. Regenerate it with `UPDATE_REPLY_SNAPSHOT=1`, like
  `tests/tool_snapshot.json`. Written first with today's texts, so every later step shows in its
  diff which replies changed. The random action GUID is replaced by `<guid>`.
- `ReplyCase(Case)` in `schema_case.py`: a `Case` with `expect` (texts the reply must contain) and
  `then` (a call built from the reply that must succeed: "each identifier shown is accepted by
  the tool that needs it"). It covers the "Stays" notes, the Rules and the calls that change
  nothing. `ReplyCase`s are not in `CASES`: the schema test requires a change.
- `tests/schema_cases/test_reply_snapshot.py` runs both lists. The final step adds the size
  budget (average and longest of the `CASES` replies, zone-list tools counted separately, each
  the measured size plus 10%) and a check that no reply mentions saving.

## Topic step recipe (steps 4–10)

For each tool of the step:

1. Look at today's reply in `tests/reply_snapshot.json`. Probe what the tool does today before you
   build on a statement of the issue (a return without storing, a silent replace, the written
   mark type).
2. Add `ReplyCase`s to the step's `reply_cases_<topic>.py`. Cover each "Stays" note, each Rule
   that applies, each no-change call and each identifier with a `then` call. These tests fail
   first.
3. Change the reply to the target text through `_reply`. Drop values, colours, formulas, shelves,
   positions and the save reminder, unless the step lists them.
4. Docstrings: a `Returns:` section that says "Markdown confirmation" (or similar) describes the new
   one-line reply. The free text names what the reply holds, if anything.
5. Tests asserting the old texts: delete `startswith("✅")` and `startswith("Successfully")`
   assertions, don't rewrite them (failures raise since #88). Delete an assertion on a dropped
   text; the XML checks prove the change. Rewrite only assertions on facts that stay. New tests
   go into new files, never into a test file near the 600-line limit.
6. Regenerate `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`). In the diff, only this
   step's tools change.

Failure messages (`ToolFailure`) stay as they are.

## Files created or modified

Created:

- `src/tableau_local_mcp/replies.py`
- `tests/test_replies.py` (unit tests of `replies.py`, moved from `tests/test_sheet_refs.py`)
- `tests/test_instructions.py`
- `tests/reply_snapshot.json`
- `tests/schema_cases/all_cases.py` (`CASES`, moved from `test_schema_cases.py`)
- `tests/schema_cases/test_reply_snapshot.py`
- `tests/schema_cases/reply_cases_sheets.py`, `reply_cases_fields.py`, `reply_cases_calcs.py`,
  `reply_cases_worksheets.py`, `reply_cases_marks.py`, `reply_cases_format.py`,
  `reply_cases_filters.py`, `reply_cases_dashboards.py`

Modified:

- `src/tableau_local_mcp/app.py`, `sheet_refs.py`, `worksheet_xml.py`
- `src/tableau_local_mcp/tools/`: `actions.py`, `annotations.py`, `calc_fields.py`,
  `dashboard_layout.py`, `dashboard_tree.py`, `dashboards.py`, `encodings.py`,
  `field_organization.py`, `field_properties.py`, `filters_datasource.py`,
  `filters_worksheet.py`, `formatting.py`, `groups_bins.py`, `parameters.py`, `sets.py`,
  `sorts.py`, `themes.py`, `tooltips.py`, `workbook.py`, `worksheets_combo.py`,
  `worksheets_create.py`, `worksheets_manage.py`, `worksheets_modify.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/schema_cases/schema_case.py`, `tests/schema_cases/test_schema_cases.py`
- `tests/test_sheet_refs.py` (reply tests leave)
- `tests/tools/test_*.py` and other tests that assert today's reply texts (about 50 files)

## Steps

1. Reply snapshot with today's texts
2. Server instructions; the reminder leaves the tool descriptions
3. `replies.py`; rename and remove of worksheets and dashboards; architecture docs
4. Fields and datasource: `field_properties`, `field_organization`, `workbook`
5. Calculations: `calc_fields`, `parameters`, `groups_bins`, `sets`
6. Worksheets: `worksheets_create`, `worksheets_combo`, `worksheets_modify`, `worksheets_manage`
7. Marks: `encodings`, `tooltips`, `themes`
8. Format and annotations: `formatting`, `annotations`
9. Filters and sorts: `filters_worksheet`, `filters_datasource`, `sorts`
10. Dashboards and actions: `dashboards`, `dashboard_layout`, `dashboard_tree`, `actions`
11. Size budget and "no reply mentions saving"

## Dependencies and constraints

- #108 changes `remove_calculated_field`, `remove_parameter`, `remove_set` too. It isn't merged.
  If it is merged before step 5, keep its folder/hierarchy line as a note in the new form.
- Running all schema cases takes about 1.2 s, so the snapshot test runs them in one test.
- Known risk: a client that ignores server instructions gets no hint to save (LLM test SAVE-01).
