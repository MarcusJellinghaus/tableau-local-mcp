# Step 1 — `tableau_list_custom_sql`: Initial SQL by length, each query once, `one-time-sql`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#180. Write the tests in `tests/tools/test_custom_sql.py` first and see them fail. Then rewrite
`tableau_list_custom_sql` in `src/tableau_local_mcp/tools/custom_sql.py` and regenerate
`tests/tool_snapshot.json`. Keep it to one function plus at most one small helper; no new module
and no data classes. Update the two doc lines under "Docs" below; change nothing else in those
files. Format the code, run the project's checks, and make this step one commit.

## WHERE

- `src/tableau_local_mcp/tools/custom_sql.py` (modify)
- `tests/tools/test_custom_sql.py` (create)
- `tests/tool_snapshot.json` (regenerate)
- `README.md`: the line of `tableau_list_custom_sql` in the tool list
- `tests/LLM_TEST_PLAN.md`: the "expected" cell of row CONN-04

## WHAT

```python
class CustomSqlInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    show_initial_sql: bool = Field(
        False, description="Show the text of Initial SQL, which may hold passwords"
    )

async def tableau_list_custom_sql(params: CustomSqlInput) -> str:
    """List the Custom SQL queries of a workbook in full, per datasource. Initial SQL, which Tableau runs when it connects, is listed with its length only.

    Args: ...
    Returns: ...
    """
```

Optional helper, if it keeps the main function short:
`_datasource_section(ds: etree._Element, show_initial_sql: bool) -> list[str]`. It returns the
lines of one datasource, or `[]` when the datasource has no Custom SQL and no Initial SQL.

Module docstring: "MCP tool that lists the Custom SQL queries of a workbook, and whether it has
Initial SQL."

### Docs

Text edits only:

- `README.md`, the line becomes:
  `` - `tableau_list_custom_sql`: List the Custom SQL queries, and whether there is Initial SQL. ``
- `tests/LLM_TEST_PLAN.md`, in CONN-04 replace
  `Custom SQL and Initial SQL shown in full. Says that it can't change SQL, and gives the changed query as text`
  with
  ``Custom SQL shown in full. Says that there is Initial SQL, and shows its text only by asking for it with `show_initial_sql`. Says that it can't change SQL, and gives the changed query as text``.
  The other cells of the row (`full`, `sample `multi``) stay. CONN-04 can't run yet because its
  sample `multi` is missing; this step doesn't change that.

## HOW

- Keep the `@mcp.tool(name="tableau_list_custom_sql", annotations=...)` decorator unchanged.
- Imports: `Field` from `pydantic`; `_real_connections` from
  `tableau_local_mcp.datasource_info`. Drop `os` if it is no longer used.
- The client sees the docstring without its Args/Returns sections (`app._client_description`).
  The text above them must therefore be exactly the two sentences of the issue, on a single
  summary line: a summary wrapped over two lines fails ruff D205, and E501 is ignored.

## ALGORITHM

```
for ds in root.findall("./datasources/datasource"):
    labels = {nc.name: nc.caption or nc.name for nc in ds "connection/named-connections/named-connection"}
    conns = _real_connections(ds)
    queries = dict.fromkeys((rel.connection, rel.name or "unnamed", (rel.text or "").strip())
                            for rel in ds.iter("relation") if type == "text" and (rel.text or "").strip())
    initial = per conn: label (parent is named-connection ? labels[parent.name] : ""),
              text = "\n".join(dict.fromkeys(v for v in (one-time-sql, initial-sql stripped) if v))
    section = [f"{caption or name}:"] + query blocks + initial lines (skip conns with empty text)
return "\n\n".join(sections) or "No Custom SQL or Initial SQL found."
```

Query block: `f"{name}{suffix}:"` followed by ```` ```sql\n{sql}\n``` ````. `suffix` is
` ({label})` with `label = labels.get(connection, connection)` when `len(conns) > 1` and
`label` isn't empty, else `""`. A query without a `connection` attribute therefore prints
`name:`, never `name ():`, the same way the Initial SQL line drops empty brackets.

Initial SQL line, with ` (label)` only when the label isn't empty:

- default: `f"Initial SQL{brackets}: {len(text)} characters, may hold passwords; show_initial_sql=true shows it"`
- `show_initial_sql`: `f"Initial SQL{brackets}:"` followed by a ```` ```sql ```` block of `text`

## DATA

- Returns `str`: the sections, joined by `"\n\n"`; each section's lines joined by `"\n"`.
- Dedupe key: `tuple[str, str, str]` = (`connection` attribute or `""`, name, stripped SQL),
  kept in an insertion-ordered `dict[tuple[str, str, str], None]`.

## TESTS

`tests/tools/test_custom_sql.py`, using the `write_twb` and `run_tool` fixtures from
`tests/conftest.py`. Assert the whole reply (`assert reply == (...), reply`), as
`tests/tools/test_workbook.py` does. The secret Initial SQL is `SET ROLE marker`
(15 characters), so `"marker" not in reply` proves it isn't shown.

1. **Initial SQL hidden by default, shown on request**, parametrized over the attributes
   `one-time-sql` and `initial-sql` on the inner connection of the named connection
   `caption='db1'`:
   - default: the reply is exactly
     `Sales:\nInitial SQL (db1): 15 characters, may hold passwords; show_initial_sql=true shows it`,
     and `"marker"` isn't in it;
   - `show_initial_sql=True`: the reply holds ```` ```sql\nSET ROLE marker\n``` ````.
2. **Two connections with Initial SQL**: one line each. One named connection has no caption,
   so it is labelled with its name.
3. **Duplicates and variants**, in one datasource with two named connections:
   - a query in the connection and repeated in `<object-graph>` is listed once;
   - listed separately: the same text under another name, the same name with another text, the
     same name and text on the other connection;
   - a query only in `<object-graph>`, where the connection holds
     `<_.fcp.ObjectModelEncapsulateLegacy.false...relation>` instead of `<relation>`, is listed;
   - a second datasource with the same name and text is listed under its own label line.
4. **Only Initial SQL** on a non-federated connection: reported without brackets, not "No
   Custom SQL".
5. **Nothing found** (a table relation only, an empty `<relation type='text'/>` whose text is
   `None`, a connection with `one-time-sql=''` and a whitespace-only `initial-sql='  '`, plus a
   `Parameters` datasource): the reply is exactly
   `No Custom SQL or Initial SQL found.`
6. **Both Initial SQL attributes on one connection**, with different values
   (`one-time-sql='SET ROLE a'`, `initial-sql='SET ROLE b'`):
   - default: one line, `Initial SQL (db1): 21 characters, ...`: the length counts
     `SET ROLE a\nSET ROLE b`, newline included;
   - `show_initial_sql=True`: the reply holds ```` ```sql\nSET ROLE a\nSET ROLE b\n``` ````.
7. **Query without a `connection` attribute** in a datasource with two named connections:
   listed as `name:` with no brackets, while a query with a `connection` attribute in the same
   datasource gets `name (db1):`.

Snapshot: run `tests/test_tool_snapshot.py` with `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}`. It
fails once by design after writing the file. Rerun it without the variable. In the
`tests/tool_snapshot.json` diff, the only change must be the new `show_initial_sql` property
(boolean, default `false`) of `CustomSqlInput`. If anything else changed, write one line to
`pr_info/.blocked.txt` and stop.

Slow or integration tests that exercise this step: `tests/test_tool_snapshot.py`,
`tests/test_mcp_client.py` (`test_tool_list_size_budget` with `TOOL_LIST_LIMIT` unchanged) and
`tests/test_tool_failures.py` (the "File not found" case of `custom_sql`). If
`test_tool_list_size_budget` fails, don't raise `TOOL_LIST_LIMIT`: write one line to
`pr_info/.blocked.txt` and stop.
