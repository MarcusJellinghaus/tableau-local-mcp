# Step 6: A new parameter never reuses a name the workbook still mentions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 6 only. TDD: write the
tests first, then the change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/tools/parameters.py`: `_next_parameter_name` and its call in
  `tableau_add_parameter`
- `tests/tools/test_parameter_remove.py` (the four-step scenario) and
  `tests/tools/test_parameters.py` (the name rule)

## WHAT

```python
def _next_parameter_name(root: etree._Element) -> str:
    """Return the lowest [Parameter N] that occurs nowhere in the workbook."""
```

The caller passes `root` instead of `params_ds`.

## ALGORITHM

```
text = unquote(etree.tostring(root, encoding="unicode"))
used = {int(n) for n in re.findall(r"\[parameter (\d+)\]", text, re.IGNORECASE)}
n = 1
while n in used: n += 1
return f"[Parameter {n}]"
```

The serialised text holds all attributes and texts; the existing parameters' own names are
part of it, so the old rule is kept.

## DATA

`str`, e.g. `"[Parameter 3]"`.

## TESTS

- `tests/tools/test_parameter_remove.py`, the four steps of the issue:
  1. "Net" = `[Amount]*[Parameters].[Parameter 1]`, Parameter 1 is "Rate"
  2. `tableau_remove_parameter` "Rate" → refused
  3. a workbook where the formula still names `[Parameters].[Parameter 1]` but no parameter
     exists: `tableau_add_parameter` "Threshold" gets `[Parameter 2]`
  4. "Net" still names `[Parameter 1]`, not Threshold
- `tests/tools/test_parameters.py`:
  - a name that occurs only in an action's link, percent-encoded
    (`%5BParameters%5D.%5BParameter%201%5D`) → skipped
  - other letter case (`[parameter 1]`) → skipped
  - a workbook without parameters or mentions → `[Parameter 1]`
- Existing `tableau_add_parameter` tests still pass
- Slow or integration tests: none
