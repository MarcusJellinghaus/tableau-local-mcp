# Step 16: `tableau_describe_hyper_table`: one line per column

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_16.md`). Implement
> step 16 only:
> 1. Write the tests.
> 2. Rewrite the reply of `tableau_describe_hyper_table`: one line per column, then the
>    sample rows pipe-separated; cells cut at 40 characters are marked, and the reply says
>    so.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/hyper.py`
- Modified: `tests/tools/test_hyper_compact.py`
- Modified: tests asserting `# Table:`, `| Column | Type | Nullable |` or `## Sample Data`;
  `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
_SAMPLE_CHARS = 40

def _cut(text: str, limit: int) -> tuple[str, bool]: ...   # (text[:limit] + "…", True) when longer
```
Steps 16 and 17 share `_cut`.

## HOW

Only the formatting inside `tableau_describe_hyper_table` changes; the table lookup and
the failures stay.

## ALGORITHM

```
lines = [f"{target_table}: {row_count:,} rows, {len(columns)} columns"]
lines += [f"{col.name.unescaped}: {col.type}, {'nullable' if nullable else 'not null'}"]
rows = first 3; if rows: "samples (first 3 rows):", header names " | ", each row " | " with NULL and _cut(…, 40)
any cut -> f"cells longer than {_SAMPLE_CHARS} characters are cut, marked with …"
SQL hint line as today, in one short line, when queries are enabled
```

## DATA

```
"Extract"."Extract": 50 rows, 1 columns
Credit Limit: integer, nullable
samples (first 3 rows):
Credit Limit
1
2
3
```

## TESTS

In `tests/tools/test_hyper_compact.py`:
- one line per column with type and nullability;
- the samples are pipe-separated;
- a text cell longer than 40 characters ends with `…` and the reply says that cells are
  cut;
- a reply without long cells has no such line.

Add the `tableau_describe_hyper_table` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none (local Hyper API process, as in the existing tests).
