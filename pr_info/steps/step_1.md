# Step 1: `tableau_add_alias` merges, removes and writes keys by datatype

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`). Implement step 1 only.
> 1. Write the tests below first and see them fail.
> 2. Change `tableau_add_alias` as described.
> 3. Update its README entry.
> 4. Make all checks pass and commit once.
>
> Don't touch `tableau_organize_folders`, the tool annotations or the input models.

## WHERE

- `src/tableau_local_mcp/tools/field_organization.py`: `tableau_add_alias`, new private helpers above it.
- `tests/tools/test_field_organization.py`: new alias tests. Keep one test file per module: if the file goes over the line limit, add it to `.large-files-allowlist` instead of splitting it.
- `tests/test_schemas.py`: extend `test_alias_is_valid`.
- `README.md`: the `tableau_add_alias` entry.

## WHAT

```python
def _alias_key(value: str, datatype: str) -> str:
    """Write an alias key the way Tableau does for the field's datatype."""
    # "string" -> f'"{value}"', "date"/"datetime" -> f"#{value}#", else value

def _bare_key(key: str) -> str:
    """Remove one surrounding pair of '"' or '#' so keys compare by value."""
    # len(key) >= 2 and key[0] == key[-1] and key[0] in '"#' -> key[1:-1]

async def tableau_add_alias(params: AddAliasInput) -> str: ...  # signature unchanged
```

`AddAliasInput` stays unchanged (`aliases: dict[Any, Any]`).

## HOW

- No new imports beyond what the module has. Keep using `_find_column_in_ds`, `_insert_after_last(col, aliases_elem, _ALIASES_PRECEDING)` and `_store_workbook`.
- Docstring, free text before `Args:`:

  > Add, change or remove aliases (display names for values) of a field. Existing aliases are kept; only the values given change. Giving a value itself as its alias (North → North) removes that alias. Values are matched exactly, so North → north sets an alias.

  Keep the example and the line about `tableau_save_workbook`.
- README: `tableau_add_alias`: Add, change or remove aliases (display names for values) of a field; existing aliases are kept.

## ALGORITHM

```
col = _find_column_in_ds(...); if col is None: return "Error: Field '…' not found …"   # 1st check, as today
if not params.aliases: return "Error: No aliases given."                              # 2nd check
if any value is not str: return "Error: Alias values must be text: <keys>"           # 3rd check, before any change
dtype = col.get("datatype", "string")
if (aliases_elem := col.find("aliases")) is None:
    aliases_elem = _insert_after_last(col, etree.Element("aliases"), _ALIASES_PRECEDING)
for original, alias in ((str(k), v) for k, v in params.aliases.items()):
    matches = [a for a in aliases_elem.findall("alias") if _bare_key(a.get("key", "")) == original]
    pos = aliases_elem.index(matches[0]) if matches else len(aliases_elem); remove all matches
    if alias == original: append original to removed if matches else to absent; continue
    insert new <alias> (set "key" = _alias_key(original, dtype), then "value" = alias) at pos; append to set_
if not aliases_elem.findall("alias"): col.remove(aliases_elem)
```

The checks run in this order: unknown field (first, as today), then empty `aliases`, then non-text values. When several apply, the first one in this order is the error returned.

Test for an existing `<aliases>` with `is None`, never with the truth value of the element: an lxml element without children is falsy, so an empty `<aliases/>` would be replaced by a second one.

Set the attributes with `.set` in the order key, value, so they keep the order Tableau writes them in.

## DATA

The reply is Markdown that starts with `Successfully updated aliases`. It names the field and the datasource caption and shows only the lines that aren't empty:

```
- **Set:** 'North' → 'N', 'East' → 'E'
- **Removed:** 'South'
- **No alias to remove:** 'West'
```

It ends with the line about `tableau_save_workbook`. Errors stay one line starting with `Error`.

## TESTS

In `tests/tools/test_field_organization.py`, add a helper `_aliases(path, field="Region") -> list[tuple[str, str]]` that returns the column's `(key, value)` pairs in document order, plus a small body builder for one column with a given datatype and existing `<aliases>` XML.

- Two calls with different values (`East → E`, then `West → W`) → both are there, in that order.
- A second call for the same value, on a column with three aliases; update the middle one → three entries in the same order, only the middle `value` changed. `North → north` counts as an update, not a removal.
- Duplicate keys (`"East"` twice plus another alias), update East → one East entry, at the first East's position; the other alias stays.
- Parametrized by datatype. The existing key is written the way Tableau writes it:

  | datatype | Tableau's key |
  |---|---|
  | `string` | `"North"` |
  | `integer` | `1` |
  | `real` | `1.5` |
  | `boolean` | `true` |
  | `date` | `#2025-01-31#` |

  Updating that value leaves one entry with the same key. A new value in the same call gets the key in the same form.
- An `integer` column with a wrongly quoted key `"1"`, then `1 → One` → one entry with key `1`.
- Parametrized removal:
  - one of two aliases → the other stays, and the reply has `Removed`;
  - the last alias → no `<aliases>` element left;
  - a value with no alias → success, the reply has `No alias to remove`, and the column is unchanged.
- Empty `aliases` → reply starts with `Error: No aliases given`, and the workbook is unchanged.
- The existing alias tests stay and pass (key `'"East"'` for the string column Region).

In `tests/test_schemas.py`, parametrize `test_alias_is_valid` over the call sequences below, so that the schema is checked after each:

| Case | Calls |
|---|---|
| single | `{East: E}` |
| merge | `{East: E}`, then `{West: W}` |
| removal | `{East: E, West: W}`, then `{West: West}` |

Unchanged and must pass: the `alias` case in `tests/test_failed_calls.py` (`{"East": 1}` fails, the workbook is unchanged) and `tests/test_tool_snapshot.py`.

Slow or integration tests: none. LLM case FLD-04 covers this step and is run by the user (see the summary).
