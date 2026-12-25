# Step 1: `_store_workbook` — one commit helper for all modifying tools

Pure refactor: behaviour is unchanged. Later steps change only the helper, not the tools.

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly: add
> `_store_workbook` to `workbook_io.py` and replace every
> `_workbook_cache[os.path.expanduser(params.filepath)] = tree` in `src/tableau_local_mcp/tools/`
> with `_store_workbook(params.filepath, tree)`, one line for one line. Rewrite the guard test
> first. No other behaviour change. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: new function
- `src/tableau_local_mcp/tools/*.py`: every module that contains
  `_workbook_cache[os.path.expanduser(params.filepath)] = tree`
- `tests/test_failed_calls.py`: `test_modifying_tools_do_not_use_the_cached_tree`
- `pyproject.toml`: `[tool.deptry]` gets `per_rule_ignores = { DEP002 = ["mcp-coder-utils"] }`.
  The dependency is declared in the plan commit (the issue requires it there, so setup
  installs it), but `src/` imports it only from step 4; step 4 removes the ignore.

## WHAT

```python
def _store_workbook(filepath: str, tree: etree._ElementTree) -> None:
    """Store a modifying tool's edited copy as the cached workbook, under the cache key of `filepath`."""
```

## HOW

- In each tool module:
  - replace the commit line with `_store_workbook(params.filepath, tree)`, keeping its indentation;
  - remove `from tableau_local_mcp.state import _workbook_cache`;
  - add `_store_workbook` to the existing `from tableau_local_mcp.workbook_io import ...` line;
  - remove `import os` where it is no longer used.
- `tools/workbook.py` still reads `_workbook_cache` in `tableau_save_workbook`; keep that import there.
- Files stay at or under 600 lines; `dashboard_layout.py`, `dashboards.py` and
  `analysis_visuals.py` must not grow.
- The `_parse_workbook_for_edit` docstring now names `_store_workbook` instead of
  `_workbook_cache[path] = tree`.

## ALGORITHM

```
_store_workbook(filepath, tree):
    _workbook_cache[os.path.expanduser(filepath)] = tree
```

## DATA

Returns `None`. The cache key is unchanged in this step (`os.path.expanduser(filepath)`).

## TESTS

Rewrite `test_modifying_tools_do_not_use_the_cached_tree` (don't delete it):

- the functions counted are those whose source contains `_store_workbook(`, instead of `_workbook_cache[`;
- the assertion stays: such a function doesn't contain `_parse_workbook(`;
- `count >= 63` stays.

`run_deptry_check` reports no issue (DEP002 for `mcp-coder-utils` is ignored).

Slow or integration tests: none. The existing suite covers the unchanged behaviour.
