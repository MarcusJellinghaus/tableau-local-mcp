# Summary: Replacing a shared worksheet filter silently ends the sharing (#204)

## Goal

In Tableau, one filter can apply to several worksheets. In the workbook, the filters of
these sheets carry the same `filter-group` number. When a filter tool replaces or removes such a
filter on one sheet, the other sheets keep the old filter, and today the reply doesn't say so.

After this change the XML written stays exactly as today: only the named sheet changes, and a
new filter never gets the old `filter-group` number. The reply names the other sheets that keep
the old filter:

- replaced (`tableau_add_worksheet_filter`, `tableau_add_relative_date_filter`):
  `No longer shared; the old filter stays on 'Sheet 2', 'Sheet 3'.`
- removed (`tableau_remove_worksheet_filter`):
  `The shared filter stays on 'Sheet 2', 'Sheet 3'.`

At most 10 sheet names, then `N more`. Each sheet is named once. No note when no other sheet
has the number. "Other sheets" means the top-level worksheets (`./worksheets/worksheet`, not the
worksheets nested in story points) other than the named sheet, with a `./table/view/filter` that
has one of the removed filters' `filter-group` numbers, whatever the field.

Reply order: head sentence, sharing note, `Also removed: filter card…` (#197), datasource note.

## Architectural / design changes

- **New core module `src/tableau_local_mcp/filter_groups.py`**, with one function:
  `_sharing_note(root, sheet_name, removed, replaced) -> str`. It reads the `filter-group`
  attribute of the removed `<filter>` elements only (the `filter-group` value of
  `user:ui-builder` / `user:ui-marker` on sets has nothing to do with it), finds the other sheets
  and returns the sentence, or `""`. It imports nothing from the package (only lxml), so it sits
  in the bottom layer of `.importlinter`, beside `replies` and `reply_stop`. #126 can reuse it.
  A code comment says that equal numbers meaning "shared" is Tableau knowledge that the repo
  doesn't prove.
- **`worksheet_xml._remove_same_field_filters`** returns the removed `<filter>` elements
  instead of their `column` values. The `filter-group` number would otherwise be gone by the time
  the reply is built. Its two callers (the add tools) take `column` from the elements.
- **`tools/filters_worksheet.py`**: each of the three tools calls `_sharing_note` once and
  passes the result to `_reply`. The remove tool collects the filters it removes in a list. Tool
  descriptions stay unchanged (only the `Returns:` sections of the docstrings change, and clients
  don't see those), so `tests/tool_snapshot.json` stays unchanged.
- The new module is needed because `worksheet_xml.py` (577 lines) and
  `tools/filters_worksheet.py` (575 lines) are close to the 600-line limit.

Out of scope (issue decision 8): filters in `<shared-views>`; other settings a replaced filter
loses (`context`, `affect-totals`, `preset`, `target`); `tableau_duplicate_worksheet`.

## Files

Created:

- `src/tableau_local_mcp/filter_groups.py`
- `tests/test_filter_groups.py` (unit tests of `_sharing_note`)
- `tests/tools/test_shared_filters.py` (tool tests)

Modified:

- `.importlinter` (layer for `filter_groups`)
- `docs/architecture/architecture.md` (bullet for `filter_groups.py`)
- `src/tableau_local_mcp/worksheet_xml.py` (`_remove_same_field_filters` return value)
- `src/tableau_local_mcp/tools/filters_worksheet.py` (three tools)
- `tests/schema_cases/reply_cases_filters.py` (two reply cases and a `prepare` helper)
- `tests/reply_snapshot.json` (regenerated)

## Steps

1. `filter_groups.py` with `_sharing_note`, its unit tests, the import layer and the
   architecture line.
2. The add tools: `_remove_same_field_filters` returns elements; the replace note in
   `tableau_add_worksheet_filter` and `tableau_add_relative_date_filter`.
3. The remove tool: the keep note in `tableau_remove_worksheet_filter`.
