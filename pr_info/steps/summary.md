# #101: Rename and remove keep sheet previews (`<thumbnails>`) consistent

## Goal

A workbook saved by Tableau holds one preview image per sheet:
`<thumbnails><thumbnail name='Sheet 1' …>`. Today no tool touches them, so a renamed sheet keeps
its old preview name and a removed sheet or dashboard leaves its preview (and its data) behind.

After this change:

- `tableau_rename_worksheet` / `tableau_rename_dashboard` rename the preview.
- `tableau_remove_worksheet` / `tableau_remove_dashboard` delete it.
- `tableau_remove_worksheet` also deletes the previews of the dashboards and stories that lost a zone.
- The four replies are one line that names only what changed and ends with "Not saved yet."

```
Renamed worksheet 'Sheet 1' → 'Sales'. Also updated: window, preview image, 2 dashboard zones, 1 action. Not saved yet.
Removed worksheet 'Sheet 1'. Also removed: window, 2 dashboard zones, 1 action, preview images of 'Sheet 1' and dashboard 'Overview'. Not saved yet.
```

## Rules (from the issue's decisions)

Thumbnails:

- **Remove** deletes every thumbnail with the sheet's or dashboard's exact name. This includes
  the preview of the other kind with the same name (the one intended exception to #98).
  `tableau_remove_worksheet` also deletes the previews of every dashboard or story that lost a zone.
- **Rename** with a really new name:
  1. deletes the previews that already have the new name (no sheet can own them);
  2. renames all previews with the old name, unless a worksheet and a dashboard (stories
     included) share the old name exactly. Only direct children of `<worksheets>` and
     `<dashboards>` count.
- **Rename to the same name** (exact string) changes nothing, stores nothing and replies
  `Renamed worksheet 'A' → 'A'. Not saved yet.` A case-only change is a real rename.
- An empty `<thumbnails>` is removed, but only when this call emptied it.
- Names are compared in Python with the workbook's own spelling, never in XPath.
- Create and duplicate stay unchanged (known limit). Outdated previews after a content change are
  a known limit, named in the README.

Replies:

- `<Head>.` + ` Also updated|removed: <items>.` (only when items exist) + ` Not saved yet.`
- Zero counts are left out. Viewpoints are updated or removed as today but not reported.
- "actions" counts changed actions, not references: `_rename_sheet_refs` and
  `_rename_dashboard_refs` return that number. Zones count each changed zone, phone layouts
  included, as today.
- Deleting a leftover preview that already had the new name is not reported. Duplicate previews
  are reported as "preview image", with no count.

Out of scope: stories aren't updated (except that a story losing a zone loses its preview),
`tsl:` links / `<Sheet name=…>` tooltips that name a worksheet, worksheets nested in a story,
`<repository-location>` and `<simple-id>` (they stay).

## Architectural / design changes

- **New core module `src/tableau_local_mcp/sheet_refs.py`** in the lowest layer, next to
  `xml_helpers`. It holds what the worksheet tools and the dashboard tools share, because tool
  modules must not import each other:
  - `_rename_thumbnails(root, old, new) -> bool`
  - `_remove_thumbnails(root, names) -> set[str]`
  - `_count(n, noun) -> str` and `_reply(head, label, items) -> str`, the shared one-line reply
  - It imports only `lxml`, so as a sibling in the `|` layer it imports no other core module.
- **`.importlinter`**: `sheet_refs` is added to the lowest layer, because the contract is
  exhaustive.
- **`docs/architecture/architecture.md`**: one bullet for `sheet_refs.py`.
- **`action_xml.py`**: `_rename_sheet_refs` and `_rename_dashboard_refs` return the number of
  changed **actions** instead of changed references. Both are used only by the rename tools.
- **Rename tools return early** when the name doesn't change. After that check every match is a
  real change, so counting stays a simple "found and set" count.
- Tool descriptions and README lines name the places that are updated instead of promising
  "all references". `tests/tool_snapshot.json` is regenerated whenever a description changes.

No new dependencies, no new tool, no change to save, I/O or the input models.

## Files

Created:

- `src/tableau_local_mcp/sheet_refs.py`
- `tests/test_sheet_refs.py`: unit tests of the new core module
- `tests/tools/test_sheet_thumbnails.py`: the new tests, kept out of the files close to 600 lines

Modified:

- `src/tableau_local_mcp/tools/worksheets_manage.py`: rename and remove worksheet
- `src/tableau_local_mcp/tools/dashboards.py`: rename and remove dashboard (572 lines; stays under 600)
- `src/tableau_local_mcp/action_xml.py`: the two counters return changed actions
- `.importlinter`
- `docs/architecture/architecture.md`
- `README.md`: four tool lines and one "Important Notes" bullet
- `tests/tool_snapshot.json`: regenerated
- Tests that check today's replies:
  - `tests/tools/test_action_refs.py`
  - `tests/tools/test_dashboards.py`
  - `tests/tools/test_sheet_names.py`
  - `tests/tools/test_sheet_names_dashboards.py`
  - `tests/tools/test_worksheets_manage.py`
  - plus any other test that asserts the old reply text of these four tools

## Steps

1. `step_1.md`: core module `sheet_refs.py` + worksheet rename (thumbnails, reply, action count)
2. `step_2.md`: worksheet remove (thumbnails of the sheet and of the dashboards that lost a zone, reply)
3. `step_3.md`: dashboard rename and remove (thumbnails, reply, action count)
