# Summary: #165 — `tableau_create_dashboard` writes a workbook Tableau can't open

## Problem

`tableau_create_dashboard` always sets `enable-sort-zone-taborder="true"` on the new `<dashboard>`. Tableau Public 2026.3.3 refuses a workbook in file format 18.1 with this attribute (`attribute 'enable-sort-zone-taborder' is not declared for element 'dashboard'`). Nothing in `src/` reads the attribute, and the schema marks it as optional.

The existing tests miss the bug: they validate against the 26.x schemas, which declare the attribute, and the `sample` fixture changes the sample's version to 26.3. So the regression test checks for the attribute directly, on an unchanged 18.1 copy of the sample.

## Design changes

- **The attribute is no longer written, in any format** (issue decision 1). No logic depends on the version and no manifest entry is added.
- **What stays the same:** existing dashboards that already have the attribute are neither repaired nor stripped (decisions 3 and 4), and `type-v2` on zones is untouched (decision 2).
- No new modules, functions, parameters or tool descriptions. `tests/tool_snapshot.json` stays unchanged; `tests/test_tool_snapshot.py` checks that.
- The schema README gets one more limit: the bundled schemas don't show which attributes an 18.1 workbook accepts.

## Files modified

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/dashboards.py` | Delete the line `dash.set("enable-sort-zone-taborder", "true")` in `tableau_create_dashboard` |
| `tests/tools/test_dashboards.py` | Add the regression test on an unchanged 18.1 copy of `demo.twbx` |
| `tests/schema_cases/schema_case.py` | Remove the attribute from `<dashboard>` in `BASE_TWB` by hand |
| `src/tableau_local_mcp/schemas/README.md` | One new bullet under "Limits" |

No files or folders are created.

## Steps

1. [step_1.md](./step_1.md): regression test, then the fix, plus the `BASE_TWB` and README changes, in one commit.
