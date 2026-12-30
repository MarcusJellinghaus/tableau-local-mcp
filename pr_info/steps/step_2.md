# Step 2 (A2): `tableau_modify_worksheet`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 1 and this file.
Implement step 2 only: tests first, then the code, then make every check pass. One commit.

Joins `tableau_rename_worksheet`, `tableau_set_worksheet_title`,
`tableau_set_worksheet_size` and `tableau_set_mark_type` into `tableau_modify_worksheet`.
75 → 71 tools.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py`: the joined tool; the old four
  tools and their models go. Moves in from `worksheet_shelves.py`: `_set_mark_class`,
  `_NO_ANGLE_NOTE`, `_other_visible_tab`, `_on_a_dashboard`, the old
  `tableau_modify_worksheet` (replaced by the joined one)
- If `worksheets_manage.py` would pass 600 lines: move `_restyle_title` and `_set_zoom`
  into `worksheet_xml.py`
- `checks/report.py`: hint `"heatmap"` → `tableau_modify_worksheet with mark_type Density …`
- Texts naming the four old tools (e.g. `dashboard_xml.py`, `worksheet_xml.py`,
  descriptions, `INSTRUCTIONS`), plus the chores of the summary

## WHAT

```python
class ModifyWorksheetInput(BaseModel):  # extra="forbid"; no str_strip_whitespace
    filepath: WorkbookPath
    worksheet_name: str = Field(..., min_length=1)
    new_name: str | None = Field(None, min_length=1, max_length=200)
    mark_type: str | None = None           # "" refused
    fit: str | None = None                 # standard, fit-width, fit-height, entire-view
    hidden: bool | None = None
    title: str | None = None               # "" or spaces only: delete the own title
    hide_title: bool | None = None
    title_font_name: str | None = None
    title_font_size: str | None = None
    title_font_color: str | None = None

@mcp.tool(name="tableau_modify_worksheet",
          annotations=tool_labels(read_only=False, destructive=False, idempotent=True))
async def tableau_modify_worksheet(params: ModifyWorksheetInput) -> str: ...
```

`width` and `height` of `set_worksheet_size` are not carried over (never supported).

## ALGORITHM

```
refuse no input (an input counts only when its value is not None: explicit null = left out)
ws = _worksheet_named(root, name); name = ws's stored name
check all first: mark_type ("" refused), fit, fonts with a blank title refused,
  hidden would leave no visible tab, new_name (_check_sheet_name, _check_sheet_rename)
before = _tree_hash(tree)
mark type → title (blank: _remove_layout_title; text: _set_layout_title with fonts;
  fonts only: _restyle_title) → hide/show title → fit (window only when fit/hidden given)
  → hidden → rename last (code of today's rename: thumbnails, zones, actions, windows)
if _tree_hash(tree) == before: return "No change: …" without storing
```

## DATA

Reply `Modified worksheet '<name>'.` (after rename: `'<old>' → '<new>'`) plus notes: mark
note, pie without angle, hidden title not recorded, sheet hidden and on no dashboard,
"The title's old font was dropped." when a new title replaced runs that had a font and no
`title_font_*` was given, the `_also("updated", …)` items of the rename.

## TESTS

- New `tests/tools/test_modify_worksheet.py`: each input alone; all together with
  `new_name` (rename last: title, fit and hidden land on the renamed sheet); rename to the
  same name with a mark type still changes the mark type; an equal call replies
  `No change` and leaves the workbook hash; case-insensitive sheet name; wrong name lists
  the sheets; blank title deletes it, with `hide_title` deletes and hides; spaces-only
  title counts as empty; mark type `""` refused; fit left out keeps a fit-width sheet;
  old font dropped note; unknown input refused (`title_text`, `old_name`); an input sent
  as explicit null is accepted next to a real change (`mark_type` with `title: null`
  keeps the title) and a call of nulls only is refused as "no input".
- `tests/test_tool_labels.py`: `modify_worksheet` idempotent, not destructive.
- Move the cases of `tests/tools/test_worksheets_manage.py`, `test_title_fonts.py`,
  `test_titles_and_texts.py`, `test_sheet_names.py`, `test_sheet_thumbnails.py`,
  `test_worksheets_modify.py`, `test_manifest_forms.py` that call the four old tools.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
