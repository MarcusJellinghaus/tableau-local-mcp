# Step 2: vulture configuration and whitelist

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: add `[tool.vulture]`
> to `pyproject.toml` and create `vulture_whitelist.py`. Do not change `src/`. Run the project's
> checks and tests, then commit (one commit).

## WHERE

- `pyproject.toml`: new section `[tool.vulture]`, placed after `[tool.pylint.messages_control]`
- `vulture_whitelist.py` (new, project root: `run_vulture_check` picks it up only under this name
  there)

## WHAT

`pyproject.toml`:

```toml
[tool.vulture]
# Ignore by rule, so new tools and validators need no whitelist entry.
ignore_decorators = ["@mcp.tool", "@field_validator", "@pytest.fixture"]
ignore_names = ["model_config", "cls"]
```

`vulture_whitelist.py`:

```python
"""Vulture whitelist: names that look unused but are kept on purpose.

The CI vulture command names this file, so it must exist even without entries.
Format: ``_.name`` (vulture's attribute-style whitelist syntax).
"""
```

Only if vulture still reports `custom_value`, append:

```python
# AddReferenceLineInput.custom_value: the input is ignored by a bug; remove this entry once #45
# is merged.
_.custom_value
```

## HOW

vulture reads `[tool.vulture]` from `pyproject.toml`; paths and `--min-confidence 60` stay in the
CI command (step 5): `vulture src tests vulture_whitelist.py --min-confidence 60`.

## ALGORITHM

```
add [tool.vulture]
create vulture_whitelist.py with the docstring
run vulture (min confidence 60)
if the only finding is custom_value: add the entry above
run vulture again -> no findings
```

## DATA

None (configuration only).

## Precondition

If vulture reports anything other than `custom_value` with the settings above, write one line to
`pr_info/.blocked.txt` naming the findings and stop.

## TESTS

- No new test files.
- Required by the issue: `run_vulture_check` passes.
- Existing tests pass; slow or integration tests: none.
