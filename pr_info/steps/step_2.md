# Step 2 — Cell formatting without thousands separators

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
> Step 1 is already done. Write the tests first and see them fail, then change the code until they
> pass. Keep the change minimal. This step produces exactly one commit: tests + implementation, all
> checks passing.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`: new module-level helper `_format_cell`, used in the
  data-row loop of `tableau_query_hyper`.
- `tests/tools/test_hyper.py`: new test `test_format_cell`; change `test_large_sort_still_works`.

## WHAT

```python
def _format_cell(value: object) -> str:
    """Format one query result value for the Markdown table.

    No thousands separators: a year or an id must read as written. Booleans are checked
    before int because bool is a subclass of int.

    Returns:
        The cell text.
    """
```

In `tableau_query_hyper`, the row loop becomes:

```python
for row in rows:
    lines.append("| " + " | ".join(_format_cell(v) for v in row) + " |")
```

Place `_format_cell` after `_check_sql`, at the end of the module.

## HOW

- A plain private function. No decorator, no new imports.
- The inline `if v is None / elif float / elif int / else` chain is removed. Its truncation to 50
  characters moves into `_format_cell` unchanged.

## ALGORITHM

```
if value is None: return "NULL"
if bool: return "true" if value else "false"
if float: return f"{value:.2f}"
if int: return str(value)
text = str(value); return text[:50] + "..." if len(text) > 50 else text
```

## DATA

Returns `str`. Examples:

- `2025` → `"2025"`
- `1234567` → `"1234567"`
- `2025.0` → `"2025.00"`
- `True` → `"true"`
- `None` → `"NULL"`

## TESTS

`tests/tools/test_hyper.py`:

- Import `_format_cell` from `tableau_local_mcp.tools.hyper`.
- `test_format_cell(value, expected)`, parametrized. It needs no Hyper.

| value | expected | covers |
|---|---|---|
| `2025` | `"2025"` | a year (Hyper returns `EXTRACT(YEAR …)` as `int`) |
| `1234567` | `"1234567"` | an id |
| `2025.0` | `"2025.00"` | a double year (Hyper returns `date_part('year', …)` as `float`) |
| `True` | `"true"` | boolean |
| `False` | `"false"` | boolean |
| `None` | `"NULL"` | NULL |
| `"x" * 60` | `"x" * 50 + "..."` | long text, unchanged behaviour |

- `test_large_sort_still_works`: replace `assert "100,000" in reply` with
  `assert "| 100000 |" in reply`. This test also covers a whole number formatted through Hyper end
  to end. Keep its docstring ("A 100,000-row sort …"), which talks about the row count, not the
  output.

Slow or integration tests: none (the project defines no markers). `test_large_sort_still_works`
starts a local Hyper process, like the other query tests in this file.
