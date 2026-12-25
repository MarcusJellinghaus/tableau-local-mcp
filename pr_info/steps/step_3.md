# Step 3: Clean up `parameters.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`).
> Remove the exception header from `src/tableau_local_mcp/tools/parameters.py` and fix
> its findings as described below, without changing behaviour or client-visible text.
> Verify with the scratch probe from step 1, run the formatter, and make exactly one
> commit containing only `parameters.py`.

## Precondition

- `.scratch/probe_31/baseline.txt` and `.scratch/test_probe_31.py` exist. If not, write
  one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/parameters.py`

## WHAT

- Delete the two header lines.
- `from mcp.types import ToolAnnotations`; 4 decorators → `ToolAnnotations(...)`, same values.
- `Optional[X]` → `X | None` (9×), `List[str]` → `list[str]` (2×);
  drop `from typing import List, Optional`.
- Validator docstrings (5×: `validate_filepath` ×3, `validate_datatype`,
  `validate_domain_type`): summary line, `Returns:` (the unchanged value),
  `Raises:` (`ValueError`).
- Helper docstrings get a `Returns:` section (DOC201):

```python
def _next_parameter_name(params_ds: etree._Element) -> str:
    """Find the next available [Parameter N] internal name.

    Returns:
        The internal name, e.g. "[Parameter 3]".
    """

def _format_param_value(value: str, datatype: str) -> str:
    """Format a parameter value for Tableau XML (strings get quotes).

    Returns:
        The value, double-quoted for string parameters.
    """
```

- SIM102 in `_format_param_value`:

```python
if datatype == "string" and not value.startswith('"'):
    value = f'"{value}"'
return value
```

- Fix anything else that fires once the header is gone.

## ALGORITHM

None (mechanical edits).

## DATA

Unchanged: tool return strings, model schemas.

## TESTS

- Test files to write or change: none (scratch probe only).
- Tests exercising this step: `tests/test_round_trips.py` (`tableau_add_parameter`),
  `tests/test_tool_snapshot.py`.
- Probe passes against the baseline.
