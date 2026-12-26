# Step 3: extract_name for describe and query

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`. Steps 1 and 2 are
> done: `_resolve_hyper_path(filepath, extract_name)` exists, and the list shows the entry
> names. Write the tests first, then the code, and make all checks pass. Produce one commit.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`
- `tests/tools/test_hyper.py`
- `tests/tool_snapshot.json`
- `tests/test_mcp_client.py`, only if the size test fails

## WHAT

Add the same field to `HyperTableInput` and `HyperQueryInput`:

```python
extract_name: str | None = Field(
    default=None,
    description=(
        "Exact name of the .hyper inside a .twbx, as tableau_list_hyper_tables shows it. "
        "If omitted, the only extract is used."
    ),
)
```

## HOW

- `tableau_describe_hyper_table` calls `_resolve_hyper_path(params.filepath, params.extract_name)`,
  and so does `tableau_query_hyper`. Nothing else in either tool changes, so a reply without
  `extract_name` for one extract stays as it is.
- Docstrings of both tools: a `.twbx` with several extracts needs `extract_name`; without it, the
  reply is an error that lists the names. `Args:` names the new field.
- Regenerate `tests/tool_snapshot.json` by running `tests/test_tool_snapshot.py` with the
  environment variable `UPDATE_TOOL_SNAPSHOT=1`. Review the diff: only the two input schemas
  gain `extract_name`. Then rerun without the variable.
- If the tool-list size test in `tests/test_mcp_client.py` fails because of the new texts, raise
  `TOOL_LIST_LIMIT` to the measured size plus 5%, as its comment asks.

## ALGORITHM

None: the choice logic is in `_resolve_hyper_path` (step 1).

## DATA

The error without a choice comes through each tool's existing prefix, for example
`Error describing table: ValueError: 'two.twbx' holds 2 extracts; set extract_name to one of: 'Data/Extracts/a.hyper' (Orders), 'Data/Extracts/b.hyper' (People)`.

## TESTS

`tests/tools/test_hyper.py`, built with `make_hyper` and `make_twbx`:

- Two extracts holding different tables:
  - describe each one by `extract_name`: its own table and column;
  - query each one: a column of the second extract works with its name;
  - describe and query without `extract_name`: the error lists both names with their captions.
    The query reply has no "**Hint:**".
- Both extracts hold `"Extract"."Extract"` with different values: describe shows each
  extract's own row count, and `SELECT SUM(...)` gives each extract's own sum.
- An unknown `extract_name` on a `.twbx`, describe and query: an error listing the available
  names.
- `extract_name` given for a `.hyper` file (`credit_limit_hyper`), describe and query: an error.
- One extract, replies unchanged: describe (`schema_name="public"`) and query
  (`SELECT COUNT(*) AS n FROM "public"."t"`) on `rich_twbx_path` without `extract_name` are
  compared with literals. Capture the literals on the unchanged code, before editing the tools.
- `tests/test_tool_snapshot.py` passes with the regenerated snapshot.

Slow or integration tests: none (the project defines no markers).
