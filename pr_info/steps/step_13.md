# Step 13 (D3): "left out keeps" in `tableau_add_totals` and `tableau_apply_theme`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 6 ("Other tools with
the same gap", rows `add_totals` and the first `apply_theme` row) and this file.
Implement step 13 only: tests first, then the code, then make every check pass. One commit.

Input names stay until step 21 (`row_totals`, `col_totals`, `font_family`, …).

## WHERE

- `src/tableau_local_mcp/tools/annotations.py` (`tableau_add_totals`)
- `src/tableau_local_mcp/tools/themes.py` (`tableau_apply_theme`)

## WHAT

- `row_totals: bool | None = None`, `col_totals: bool | None = None`: left out keeps,
  `true` adds, `false` removes; a call with neither is refused.
- `apply_theme`: each setting (background, font, band colours, …) is written only when
  its input is given; settings not given stay on the sheet.

## ALGORITHM

```
add_totals: for each side given: True → write its grand totals, False → remove them
apply_theme: per sheet, per given input: replace only that format; never clear a style rule wholesale
```

## DATA

Replies as today; `add_totals` names what was switched on and off.

## TESTS

- New `tests/tools/test_left_out_inputs.py`: `row_totals: true` alone keeps column
  totals; both `false` removes both; neither refused; a theme with only a font keeps
  background and band colours.
- `tests/tools/test_annotations.py`, `test_themes.py`: change cases that relied on the
  old resets.
- Slow/integration: none.
