# Step 1: Move the key helpers of #109 to a new core module `value_keys.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only.
> Move `_alias_key` (renamed `_value_key`) and `_bare_key` from
> `tools/field_organization.py` to the new core module `value_keys.py` without changing
> their behaviour. Run the project's checks and make one commit.

## Precondition

`_alias_key` and `_bare_key` are defined in
`src/tableau_local_mcp/tools/field_organization.py`. If they aren't, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/value_keys.py` (new): gets the two functions. `xml_helpers.py`
  already has 582 lines, so the helpers don't go there: it would pass the 600-line limit.
- `src/tableau_local_mcp/tools/field_organization.py`: drops them and imports them
- `.importlinter`: `value_keys` joins the bottom layer, next to `xml_helpers`:
  `app | state | xml_helpers | value_keys | models_common | twb_writer | datasource_info`.
  The layers contract is exhaustive, so the check fails without this line.
- `docs/architecture/architecture.md`: one line in the module list,
  `` - `value_keys.py`: write and compare values as Tableau writes them in alias keys and set members ``

## WHAT

```python
# src/tableau_local_mcp/value_keys.py — no imports from the package
def _value_key(value: str, datatype: str) -> str: ...   # was _alias_key
def _bare_key(key: str) -> str: ...                     # unchanged
```

The module docstring says it writes and compares values the way Tableau writes them.
The docstring of `_value_key` says that it writes a value the way Tableau writes it in an
alias key or a set member: `"value"` for strings, `#value#` for dates and datetimes, else
the value as it is.

## HOW

- Use `move_symbol` to move both functions to `src/tableau_local_mcp/value_keys.py` (it
  creates the file), then `rename_symbol` for `_alias_key` → `_value_key`.
- `field_organization.py` imports both from `tableau_local_mcp.value_keys`, in its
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
- lint-imports passes with the new layer entry.
- Slow or integration tests: none.
