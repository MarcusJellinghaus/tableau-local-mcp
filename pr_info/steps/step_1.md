# Step 1: Core module `filter_groups.py` with `_sharing_note`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the tests first, then the code. One commit: tests, code, `.importlinter` and the
architecture line, with all project checks passing.

## WHERE

- Create `src/tableau_local_mcp/filter_groups.py`
- Create `tests/test_filter_groups.py`
- Modify `.importlinter`: add `filter_groups` to the bottom-but-one layer, the one with
  `app | state | xml_helpers | value_keys | xml_order | models_common | twb_writer |
  datasource_info | sheet_refs | replies | reply_stop` (append `| filter_groups`).
- Modify `docs/architecture/architecture.md`: one bullet after the `replies.py` bullet, e.g.
  "`filter_groups.py`: the other worksheets that share a removed filter through its
  `filter-group` number, as the reply note of the filter tools (`_sharing_note`); imports
  nothing from the package".

## WHAT

```python
_MAX_SHEETS = 10  # sheets the note names before "N more"

def _sharing_note(
    root: etree._Element,
    sheet_name: str,
    removed: list[etree._Element],
    replaced: bool,
) -> str:
    """Name the other worksheets that keep a removed filter's filter group."""
```

Module docstring: the other sheets of a filter's `filter-group`; imports nothing from the
package. Code comment at the lookup: that equal `filter-group` numbers mean "shared" is Tableau
knowledge, not proven by the repo; only the attribute on `<filter>` is read (the
`filter-group` value of `user:ui-builder` on sets is unrelated); story points hold nested
worksheets with their own filters, so only `./worksheets/worksheet` counts.

## HOW

- Imports: `from lxml import etree` only.
- No caller yet; steps 2 and 3 call it from `tools/filters_worksheet.py`.

## ALGORITHM

```
groups = {g for f in removed if (g := f.get("filter-group"))}
if not groups: return ""
sheets = [ws.get("name", "") for ws in root.findall("./worksheets/worksheet")
          if ws.get("name") != sheet_name
          and any(f.get("filter-group") in groups for f in ws.findall("./table/view/filter"))]
if not sheets: return ""
names = [f"'{s}'" for s in sheets[:_MAX_SHEETS]] + ([f"{len(sheets) - _MAX_SHEETS} more"] if len(sheets) > _MAX_SHEETS else [])
listed = ", ".join(names)
return f"No longer shared; the old filter stays on {listed}." if replaced else f"The shared filter stays on {listed}."
```

## DATA

- Returns `str`: one of the two sentences, or `""`.
- Sheets in document order, each once (one entry per worksheet by construction).

## TESTS

`tests/test_filter_groups.py`, workbooks built with `etree.fromstring` from a small helper
(`<workbook><worksheets>` with `<worksheet name=…><table><view><filter column=… filter-group=…/>`):

- Two sheets in group `1`, removed filter of Sheet 1 with group `1`, `replaced=True` →
  `"No longer shared; the old filter stays on 'Sheet 2'."`
- Same with `replaced=False` → `"The shared filter stays on 'Sheet 2'."`
- Three sheets in one group → names `'Sheet 2', 'Sheet 3'` in document order.
- Removed filter without `filter-group` → `""`.
- A number no other sheet has → `""`.
- Another sheet's filter with the same number on another field counts.
- Two groups on the removed filters (sheet A shares `1`, sheet B shares `2`, sheet C shares
  both) → each sheet named once.
- 12 other sheets in the group → 10 names, then `2 more`.
- A worksheet nested in a story point (`./dashboards/dashboard[@type-v2='storyboard']/
  story-points/story-point/currentDeltas/worksheet` with a `table/view/filter` of the same
  number) → not named.
- The named sheet itself is never named.

Slow or integration tests: none.
