# basic

## Purpose

A small sample workbook for tests of the MCP server.

## Files

- `demo.twbx`: packaged workbook, holding `demo.twb` and a Hyper extract of the data.
- `demo.csv`: the source data, beside the workbook (not embedded in the `.twbx`).

## Data

`demo.csv`, 50 rows of made-up sales.

| Field | Type | Example |
|---|---|---|
| Order Date | date | 2025-01-14 |
| Region | text | South |
| Product | text | Doohickey |
| Amount | number | 1846.50 |

## Sheets

| Sheet | Shows |
|---|---|
| Sheet 1 | Product on rows, SUM(Amount) |

## Dashboards

None.

## Note

`demo.twb` has no Tableau fingerprint; after re-saving in Tableau, run `tableau-local-mcp fingerprint strip tests/sample_workbooks/basic/demo.twbx` (CI checks it).
