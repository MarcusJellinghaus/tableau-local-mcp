# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

docs/architecture/architecture.md:99 — low — The `_sheet_settings` entry lists only axis titles and fixed ranges. Steps 9 and 10 added legends shown or hidden and the compute using of a sheet's table calculations, but the architecture doc does not mention them.

**Decisions**:

tasks

- Update the `_sheet_settings` entry in docs/architecture/architecture.md (around line 99) so it lists everything the sheet details now show: axis titles and fixed ranges, plus legends shown or hidden and the compute using of the sheet's table calculations.

**Changes**:

applied
applied

## Round 2 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/describe/sheets.py:265` — medium — The compute-using reader only looks at the copy of the calculation in `<datasource-dependencies>`. When someone changes Compute Using on a sheet in Tableau, Tableau most likely writes it as a `<table-calc>` on the field's `<column-instance>`, and that setting overrides the field's default. So for workbooks edited in Tableau, the sheet details can show the field's default as if it were the sheet's own setting, which is the kind of misleading reply #194 is meant to remove. This is reasoned from how Tableau stores the file, not checked against a real workbook. The step 10 plan left out only quick table calculations (`pcto:` and similar), not field instances. Suggested fix: read the instance's `<table-calc>` first, and fall back to the copy when there is none.

`src/tableau_local_mcp/tools/worksheets_manage.py:364` — low — Font options with an empty or whitespace-only `title_text` still fail with "font_name, font_size and font_color need title_text." That is misleading, because the caller did pass `title_text`. Now that font options work without `title_text`, the message should say the text must not be empty.

**Decisions**:

tasks

- In src/tableau_local_mcp/describe/sheets.py (around line 265), change the compute-using reader so it first reads the `<table-calc>` on the sheet's `<column-instance>` for the field, and only falls back to the calculation's copy in `<datasource-dependencies>` when the instance has none. Add a test with a sample sheet whose column-instance `<table-calc>` differs from the field's default, and check that the sheet details show the instance's compute using.
- In src/tableau_local_mcp/tools/worksheets_manage.py (around line 364), when font_name, font_size or font_color are given with a `title_text` that is empty or only whitespace, return an error saying the title text must not be empty, not 'font_name, font_size and font_color need title_text'. Keep the current message for the case where `title_text` is missing. Add a test for the empty/whitespace case.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
