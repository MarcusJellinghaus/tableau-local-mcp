# Step 4 — `tableau_apply_theme` validates first and changes nothing without settings

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/themes.py`: `tableau_apply_theme`
- `tests/tools/test_themes.py` (new)

## WHAT

No new functions; the existing body is reordered so that all checks run before PASS 1 (purge).

## ALGORITHM

```
all_ws = root.findall(".//worksheet"); unknown = [n for n in worksheet_names or [] if n not in names]
if unknown: return "Error: Worksheet(s) not found: …"
dash = None; if dashboard_name: loop root.findall(".//dashboard") comparing get("name"); none -> error
if dashboard_background_color and not dashboard_name: return "Error: dashboard_background_color needs dashboard_name."
if no setting given (all colour/font/border/band/mark/palette fields None and hide_gridlines False):
    return "No theme properties were provided."              # tree untouched
PASS 1 purge + PASS 2 inject as now; palette as now; dashboard colour uses `dash` from above
```

- A valid `dashboard_name` without `dashboard_background_color` is ignored (no error, no change).
- Only a dashboard colour or palette still runs PASS 1, as the docstring says.
- New dashboard `<style>`: insert at `index(layout-options) + 1`, or 0 without `<layout-options>`.
- Change report adds `Header Font → <header_font_family>` when given.

## DATA

Success reply unchanged in shape. Errors start with `Error:` and leave the tree unchanged.

## TESTS

`tests/tools/test_themes.py`, with `sheet_workbook(["Amount"], ["Region"])`; dashboards built with
`tableau_create_dashboard` (placing "Sheet 1"):

- apply `background_color`, then apply with no settings → "No theme properties were provided." and
  the `background-color` formats still there
- only `header_font_family` → reply lists the header font, not "No theme properties"
- parametrized errors with tree unchanged: unknown `dashboard_name` (with and without colour),
  `dashboard_background_color` without `dashboard_name`, one unknown name among `worksheet_names`
- valid `dashboard_name` without `dashboard_background_color` and no other setting → no `Error:`
  in the reply, tree unchanged (`etree.tostring` of the cached root equal before and after)
- only `dashboard_background_color` + `dashboard_name` → worksheet `background-color` formats from an
  earlier call are removed, dashboard rule has the colour
- dashboard named `Bob's` → colour applied, no error
- dashboard created with a title, its `<style>` removed from the cached tree, colour applied → new
  `<style>` is the element right after `<layout-options>`

Slow/integration tests: none.
