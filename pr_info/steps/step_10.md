# Step 10: `tableau_analyze_visuals` reads image and web zones

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_10.md`). Implement step 10 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Decision implemented

`tableau_analyze_visuals`: its image/web branch must read the new form.

## WHERE

- `src/tableau_local_mcp/tools/analysis_visuals.py` (`_analyze_dashboard`)
- Create `tests/tools/test_analysis_visuals.py` (mirrors `tools/analysis_visuals.py`)

## WHAT / HOW

In `_analyze_dashboard`:

- the branch `elif z_info["type"] in ["image", "web"]` becomes `in ("bitmap", "image", "web")`, and
  `url = zone.get("url") or zone.get("image-file-url") or zone.get("param", "")`;
- the exclusion `z_info["type"] not in ["image", "web"]` gets `"bitmap"` too, so the URL isn't shown as a worksheet.

## ALGORITHM

None.

## DATA

The zone line shows `url: \`<url>\``, as today for the old form.

## TESTS

`tests/tools/test_analysis_visuals.py` (uses `dashboard_workbook`): add an `image` and a `web` object with different URLs
(`add_dashboard_object`), run `tableau_analyze_visuals` → the reply contains both URLs as
``url: `…` ``, and neither appears as a worksheet.

Slow / integration tests: none.
