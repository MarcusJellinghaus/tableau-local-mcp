# Step 1: describe_workbook shows fits

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`, then implement step 1 only.
> Write the tests first, then the code. Keep it minimal and leave the project's checks and
> tests passing.

## WHERE

- `src/tableau_local_mcp/dashboard_fits.py`
- `src/tableau_local_mcp/dashboard_layout_xml.py`
- `src/tableau_local_mcp/tools/describe_workbook.py`
- `README.md`, `docs/architecture/architecture.md`
- new `tests/tools/test_describe_sheet_places.py`

## WHAT

```python
# dashboard_fits.py
def _fit_word(vp: etree._Element | None) -> str
def _dashboard_window(root: etree._Element, name: str) -> etree._Element | None
def _dashboard_fits(root: etree._Element, dashboard_name: str) -> dict[str, str]

# dashboard_layout_xml.py
def _format_zone_block(layout: DashboardLayout, fits: Mapping[str, str] | None = None) -> str
```

## HOW

- `_dashboard_window` is the lookup now inside `_add_viewpoint`; both use it.
- The words are the keys of `_FIT_WORDS`. `standard`, no zoom and any other zoom type give
  `""`.
- `_format_zone_block` appends the fit to lines of zones with `kind == "worksheet"`, at the
  end of the line (after `hidden`). `_zone_line` and `Zone` don't change.
- `_details` passes `_dashboard_fits(root, db.get("name", ""))`.
- For a worksheet, `_details` reads `viewpoint` of `_find_worksheet_window(root, name)`
  (from `worksheet_xml`) and adds the line after the settings and shared filters.
- `describe_workbook` docstring and `README.md`: name both fits. Say the sheet's fit is that
  of its own tab. Don't suggest that `modify_worksheet` changes a dashboard fit.
- Regenerate the description snapshot as `tests/test_tool_snapshot.py` describes.

## ALGORITHM

```
_fit_word(vp):   zoom = vp.find("zoom") if vp is not None
                 return zoom type if it is in _FIT_WORDS else ""
_dashboard_fits: for vp in window.findall("viewpoints/viewpoint"):
                     if word := _fit_word(vp): fits[vp name] = word
```

## DATA

- Worksheet details: `fit in its own tab: entire-view` (left out for the default).
- Dashboard item line: `3 worksheet Sheet 1 0,0 100000×100000 fit-height`.

## TESTS

New file, with prepared XML (`write_twb`):

- Parametrized over `fit-width`, `fit-height`, `entire-view`: on a sheet window and on a
  dashboard viewpoint.
- No zoom and an unknown zoom type: no fit on either.
- The sheet's own fit doesn't show on the dashboard line, and the reverse.

Update existing exact-reply tests of `describe_workbook` only where the new output appears.

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`.
