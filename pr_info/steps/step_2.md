# Step 2 — Description of `tableau_describe_hyper_table` without SQL

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` of issue #103.
> Write the test first and see it fail, then implement. Only the docstring sentence changes.
> One commit for the step.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`, docstring of `tableau_describe_hyper_table`
- `tests/test_mcp_client.py`

## WHAT

In the docstring of `tableau_describe_hyper_table`,
`Use this to understand the data structure before writing SQL queries.` becomes
`Use this to understand the data structure.`

## HOW

Docstring edit only. The reply's hint to `tableau_query_hyper`, shown only when SQL is on, stays.

## ALGORITHM

None.

## DATA

The tool description sent to clients has no "SQL".

## TESTS

`tests/test_mcp_client.py`, new test. It checks this one tool only: `tableau_list_custom_sql`
rightly says "Custom SQL queries".

```python
def test_describe_hyper_table_does_not_mention_sql() -> None:
    tools = {tool.name: tool for tool in _list_tools().tools}
    assert "SQL" not in (tools["tableau_describe_hyper_table"].description or "")
```

Slow or integration tests: none.
