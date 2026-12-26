# Step 2: Stopping point in `tableau_list_custom_sql`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`). Implement
> step 2 only: add a test for the stopping point of `tableau_list_custom_sql`, then call
> `_fit` from `reply_stop.py` (step 1). The content of the reply (#180) stays as it is.
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/custom_sql.py`
- Modified: `tests/tools/test_custom_sql.py` (one test; the file is short), or a new
  `tests/tools/test_custom_sql_stop.py` if `test_custom_sql.py` would pass 600 lines

## WHAT

`tableau_list_custom_sql` returns `_fit(sections, sep="\n\n")`, with no hint: the tool has
no filter.

## HOW

`from tableau_local_mcp.reply_stop import _fit`. The empty case keeps its reply
"No Custom SQL or Initial SQL found."

## ALGORITHM

```
sections = [...]                     # unchanged
if not sections: return "No Custom SQL or Initial SQL found."
return _fit(sections, sep="\n\n")
```

## DATA

A reply below the stopping point is unchanged, byte for byte. Above it, the reply ends
after a complete datasource section, followed by `N of M shown`.

## TESTS

- A workbook with many datasources, each holding one long Custom SQL query, so that the
  reply passes `STOP_CHARS`. Check that:
  - it ends with `N of M shown` and no hint;
  - every shown section is complete;
  - the length is at most `STOP_CHARS`.
- The existing tests keep passing unchanged.

Slow or integration tests: none.
