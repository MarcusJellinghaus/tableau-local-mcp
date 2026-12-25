# Step 6 — `workbook.py`: datasources and calculated fields in the structure summary

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_6.md`). Implement step 6 only:
> write the tests in `tests/tools/test_workbook.py` (new) first, see them fail, then change
> `src/tableau_local_mcp/tools/workbook.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`
- `tests/tools/test_workbook.py` (new; uses the `write_twb` and `run_tool` fixtures)

## WHAT

`tableau_read_workbook_structure` (signature unchanged).

## HOW

- `datasources = root.findall("./datasources/datasource")` instead of `.//datasource`.
- Calculated fields: count direct `column` children that have a `calculation` child; skip the count for
  the datasource named `Parameters`.

## ALGORITHM

```
for ds in root.findall("./datasources/datasource"):
    ... connection lines unchanged ...
    if ds.get("name") != "Parameters":
        calcs = [c for c in ds.findall("column") if c.find("calculation") is not None]
        if calcs: lines.append(f"  - Calculated fields: {len(calcs)}")
```

## DATA

Markdown reply: `## Datasources (N)` with N = top-level datasources; `- Calculated fields: K` lines now
appear.

## TESTS

`tests/tools/test_workbook.py`:
- Workbook with one datasource (two calculated fields), a `Parameters` datasource with one parameter
  column holding a `<calculation>`, and a worksheet referencing the datasource:
  - reply contains `## Datasources (2)` (today 3: the worksheet reference counts);
  - reply contains `Calculated fields: 2` (today missing);
  - no calculated-field line for `Parameters`.

Slow / integration tests: none.
