# Step 1: `tableau_apply_theme` counts `header_font_family` as a change

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only: write
the test first, see it fail, then make the change. One commit.

Precondition: if `tableau_apply_theme` already adds an entry to `changes` for
`params.header_font_family` (#45 merged first), skip the code change, keep the test, and check it
passes.

## WHERE

- `src/tableau_local_mcp/tools/themes.py`, function `tableau_apply_theme`, block
  "Build change report".
- New test file `tests/test_failed_calls.py`.

## WHAT

No new functions. One added report entry in `tableau_apply_theme`.

## HOW

In the "Build change report" block, after the `header_font_color` entry, add:

```python
if params.header_font_family:
    changes.append(f"Header Font → {params.header_font_family}")
```

A call with only `header_font_family` then reaches the existing
`_workbook_cache[...] = tree` line and returns the success reply.

## ALGORITHM

None.

## DATA

Reply for a header-font-only call: `"Successfully applied theme **<name>** to N worksheet(s): ..."`,
with the list item `- Header Font → <font>`.

## TESTS

`tests/test_failed_calls.py` (new file; module docstring: tool calls that fail leave the cached
workbook unchanged, and changes that succeed are stored).

- `test_apply_theme_header_font_only_is_a_change(rich_twb_path)`:
  - run `themes.tableau_apply_theme(themes.ApplyThemeInput(filepath=..., theme_name="T",
    header_font_family="Georgia"))` with `asyncio.run`
  - assert the reply starts with `"Successfully applied theme"` and contains `"Georgia"`
  - assert `state._workbook_cache[str(rich_twb_path)]` has
    `.//worksheet[@name='Sheet 1']//style-rule[@element='header']/format[@attr='font-family'][@value='Georgia']`

Slow or integration tests: none.
