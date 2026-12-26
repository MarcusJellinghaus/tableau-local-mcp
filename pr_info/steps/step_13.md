# Step 13: tooltip

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 13 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/tooltips.py` (`tableau_set_tooltip`)
- Tests: `tests/schema_cases/cases_annotations.py` (new, added to `CASES`),
  `tests/tools/test_tooltips.py` (new)

## WHAT

- The tooltip goes into the first pane at its schema place:
  `_insert_in_order(pane, "customized-tooltip", _PANE_ORDER)`-style placement, i.e. before
  `<customized-label>` and `<style>`.
- An empty `<panes>` gets a pane through `_first_pane(table)`; the tooltip never goes into
  `<view>` or `<table>`.
- Each segment's `fontcolor` and `fontsize` are checked with `_check_font(fontsize, fontcolor)`
  (`dashboard_xml`); `'red'` or `'9pt'` → `Error: …`.

## HOW

- `_build_tooltip_xml` checks the fonts first (raises `ValueError`, caught as `Error: …`).
- An existing `customized-tooltip` in the first pane is replaced at its position; otherwise
  the new one is created with `_insert_in_order(pane, "customized-tooltip", _PANE_ORDER)` and
  filled (move the children of the built element into it, or build directly into it).
- Worksheet without `<table>` → `Error` as today.

## ALGORITHM

```
for line in tooltip_lines: for seg in line["segments"]: _check_font(str(fontsize) if fontsize is not None else None, fontcolor or None)
pane = _first_pane(table)
old = pane.find("customized-tooltip")
new = built tooltip
if old is not None: old.addnext(new); pane.remove(old)
else: _insert_in_order(pane, "customized-tooltip", _PANE_ORDER) and fill it with new's children
```

## DATA

Reply as today.

## TESTS

- Cases: tooltip on Sheet 1; on a pane with `<style>` and `<customized-label>` (`prepare`
  adds both to Sheet 2's pane); on an empty `<panes>` (`prepare`).
- `test_tooltips.py`: `fontcolor='red'` and `fontsize='9pt'` return `Error` and leave the cache
  unchanged; setting twice leaves one tooltip.
- Slow / integration tests: none.
