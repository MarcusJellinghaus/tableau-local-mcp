# Summary — #138 Titles and texts: hidden sheet titles come back, given texts are dropped

## Goal

Calls that report success must do what was asked:

- A sheet whose title is hidden is placed on a dashboard without its title.
- A given text is written, named in the reply, or refused with an error — never dropped silently.
- Unknown keys in a layout node are an error that names the valid keys.

Some calls that succeed today become errors: that is intended. A refused call leaves the
workbook unchanged (the tools already edit a copy that is stored only on success).

## Architectural / design changes

1. **Hidden title is read where hiding writes it.** `_hide_title` stores "hidden" as a worksheet
   window whose `<cards>` hold no title card (a window without `<cards>` is not hidden: `_show_title`
   could not undo it). A new helper `_apply_hidden_titles(root, zones)` in
   `worksheet_xml.py` (next to `_hide_title` / `_show_title`) reads exactly that and sets
   `show-title="false"` on the given zones that show a hidden sheet itself (`_zone_kind ==
   "worksheet"`, so filter cards and legends are skipped). The window is found by class and name
   with `.get()` (no XPath literal, no `_worksheet_window`, which would create a window).
2. **One post-pass per placing tool, no change inside the layout loops.**
   `tableau_create_dashboard` and `tableau_build_layout_tree` call the helper once on all zones of
   the dashboard (all of them are new); `tableau_modify_dashboard` calls it on the one zone that
   `add_worksheet` creates, so existing zones keep their own setting.
3. **`tableau_set_worksheet_title`: text and visibility are independent.** `title_text` becomes
   optional. Four rules replace the old either/or: neither given → error; font options without a
   text → error; the text is written when it is non-empty (or `""` without `hide_title`, as
   today); then the title is hidden (`hide_title=True`) or shown (otherwise).
   `_show_title` also treats `show-title="0"` as hidden.
4. **Given text is never dropped.**
   - `tableau_create_dashboard` writes `title` even with `show_title=False` and adds a note.
   - New helper `_has_text(text)` in `dashboard_xml.py`: text is visible once `<b>`/`<i>` tags
     are removed and whitespace stripped. Used by `tableau_add_dashboard_object` and
     `tableau_build_layout_tree`; each tool raises its own message.
   - `tableau_add_dashboard_object` refuses `text` without visible text, and visible
     `text_content` with `blank`, `image` or `web`.
5. **Layout node keys have one source of truth.** `_NODE_KEYS` in `dashboard_tree.py` maps each
   node type to its own keys; valid keys are `type`, the own keys, `x`, `y`, `w`, `h`. The type
   list in the "Unknown node type" message is derived from it. Keys are checked right after the
   type, before x/y/w/h. A node without `type` stays a `vert` container.

## Defaults chosen where the issue is silent

- A node without `type` stays `vert`: `{"worksheets": [...]}` fails as an unknown key in a vert node.
- `text_content=""` (or blank) with `blank`, `image`, `web` is not an error: no text is lost.
- Font options with `title_text=""` are an error: an empty text counts as no text.

## Files

Created:

- `tests/tools/test_titles_and_texts.py` — steps 1–4
- `pr_info/steps/summary.md`, `pr_info/steps/step_1.md` … `step_5.md`

Modified:

- `src/tableau_local_mcp/worksheet_xml.py` — `_apply_hidden_titles` (step 1), `_show_title` "0" (step 2)
- `src/tableau_local_mcp/tools/dashboards.py` — post-pass calls (step 1), title note (step 3)
- `src/tableau_local_mcp/tools/dashboard_tree.py` — post-pass call (step 1), node keys and text (step 5)
- `src/tableau_local_mcp/tools/worksheets_manage.py` — `tableau_set_worksheet_title` (step 2)
- `src/tableau_local_mcp/dashboard_xml.py` — `_has_text` (step 4)
- `src/tableau_local_mcp/tools/dashboard_layout.py` — text checks in `tableau_add_dashboard_object` (step 4)
- `docs/architecture/architecture.md` — `worksheet_xml.py` line mentions title hiding (step 1)
- `tests/tool_snapshot.json` — `title_text` no longer required (step 2)
- `tests/test_mcp_client.py` — `TOOL_LIST_LIMIT`, only if the new description text needs it (step 2)
- `tests/tools/test_dashboard_tree.py` — node keys and text values (step 5)

## Constraints

- `tools/dashboards.py` has 583 lines; the limit is 600. `tests/tools/test_dashboard_layout.py` is
  at the limit: no new tests there.
- The schema accepts all these cases, so tests check content and replies, not schema errors.

## Steps

1. Hidden titles stay hidden when a sheet is placed later
2. `tableau_set_worksheet_title`: optional `title_text`, text and visibility independent
3. `tableau_create_dashboard`: title with `show_title=False` is written and noted
4. `tableau_add_dashboard_object`: no empty text zones, no dropped `text_content`
5. `tableau_build_layout_tree`: unknown node keys and bad or empty text are errors
