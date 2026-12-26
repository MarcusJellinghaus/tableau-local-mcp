# Step 1: Move the key helpers of #109 to `xml_helpers.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only.
> Move `_alias_key` (renamed `_value_key`) and `_bare_key` from
> `tools/field_organization.py` to `xml_helpers.py` without changing their behaviour.
> Run the project's checks and make one commit.

## Precondition

`_alias_key` and `_bare_key` are defined in
`src/tableau_local_mcp/tools/field_organization.py`. If they aren't, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: gets the two functions
- `src/tableau_local_mcp/tools/field_organization.py`: drops them and imports them

## WHAT

```python
def _value_key(value: str, datatype: str) -> str: ...   # was _alias_key
def _bare_key(key: str) -> str: ...                     # unchanged
```

The docstring of `_value_key` says that it writes a value the way Tableau writes it in an
alias key or a set member: `"value"` for strings, `#value#` for dates and datetimes, else
the value as it is.

## HOW

- Use `move_symbol` to move both functions, then `rename_symbol` for
  `_alias_key` → `_value_key`.
- `field_organization.py` imports both from `tableau_local_mcp.xml_helpers`, in its
  existing import block.
- No other change in `tableau_add_alias`.

## ALGORITHM

None: the code moves as it is.

## DATA

Unchanged.

## TESTS

- No new tests: `tests/tools/test_field_organization.py` (e.g.
  `test_alias_key_follows_datatype`, `test_alias_wrongly_quoted_integer_key_is_rewritten`)
  covers both functions through the tool and must pass unchanged.
- Slow or integration tests: none.
