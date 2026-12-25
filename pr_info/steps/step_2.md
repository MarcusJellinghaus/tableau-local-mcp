# Step 2: Clean up `dashboard_layout.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`), then implement
> step 2. Clean up `src/tableau_local_mcp/tools/dashboard_layout.py` until the scratch
> probe passes and all checks are green. Produce exactly one commit containing only
> `dashboard_layout.py`.

## Precondition

- `.scratch/test_probe_35.py` and `.scratch/probe_35_baseline.json` exist (from step 1).
  If either is missing: write one line to `pr_info/.blocked.txt` and stop. Don't
  recreate the baseline: `dashboards.py` has already changed.

## TESTS (first)

- In `.scratch/test_probe_35.py`, set `CLEANED = {"dashboards", "dashboard_layout"}`.
- Run
  `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_35.py"], env_vars={"PYTHONHASHSEED": "0"})`.
  It fails (red), because the five model docstrings and the `Returns:` section are missing.
- Committed tests: none changed. Slow or integration tests: none.

## WHERE

`src/tableau_local_mcp/tools/dashboard_layout.py`

## WHAT

1. Delete the three header lines (lines 1–3).
2. Run ruff fix with `select=["UP006", "UP035", "UP045", "F541", "F401"]`. This handles
   `Optional[X]` → `X | None` (×17), removes the then unused `from typing import Optional`
   (`F401`; `UP035` doesn't cover `Optional`), and drops
   the `f` on placeholder-less `**Important:**` strings. `git status` must show only
   `dashboard_layout.py` changed.
3. Docstrings for the five models (D101), worded exactly as in the summary table:
   `AddDashboardObjectInput`, `AddDashboardFilterInput`, `AddDashboardContainerInput`,
   `SetDashboardLayoutInput`, `SetDashboardDeviceInput`.
4. Docstrings for the five tools with `description=` (D103): one summary line plus a
   one-line `Returns:` only. The file must stay under 600 lines (about 587).
5. `tableau_build_layout_tree`:
   - Decorator: `annotations=ToolAnnotations(title="Build Hierarchical Layout Tree", readOnlyHint=False)`.
   - Docstring: keep the existing text and append (DOC201)
     ```
     Returns:
         Markdown confirmation, or a one-line error message.
     ```
   - Nested helper, typed in place and still nested:
     `def _build_zone(node: dict[str, Any], parent: etree._Element, next_id_ref: list[int]) -> None:`
6. `BuildLayoutTreeInput.layout_tree: dict` → `dict[Any, Any]`. Its docstring stays unchanged.
7. `tableau_add_dashboard_filter`: replace the two worksheet loops with one:
   ```python
   ws = None
   for w in root.findall(".//worksheet"):
       if w.get("name") == params.worksheet_name:
           ws = w
           break
   if ws is None:
       return f"Error: Worksheet '{params.worksheet_name}' not found."
   ```

## HOW

- Imports: `from typing import Any` and `from mcp.types import ToolAnnotations`, in
  isort order. The formatter or ruff fix sorts them.
- `_find_ws_datasource(root, ws)` now receives `etree._Element` (narrowed by the
  `is None` return). This fixes mypy `arg-type`.

## ALGORITHM

Worksheet lookup in `tableau_add_dashboard_filter`:
```
ws = first worksheet whose name == params.worksheet_name, else None
if ws is None: return "Error: Worksheet '<name>' not found."
ds, ds_name = _find_ws_datasource(root, ws)
... rest unchanged
```

## DATA

Return values and XML are unchanged. The `list_tools()` dump differs only by the five
model `description` entries and `tableau_build_layout_tree`'s added `Returns:` section.
Its annotations must be identical.

## Checks

- The project's checks must pass on this module with the headers gone. pylint is run
  explicitly. mypy runs with `lxml-stubs` installed.
- The probe passes with the new `CLEANED` set.
- The file-size check passes.
- Full test suite green with an unchanged test count, including the tool snapshot.
- Run the formatter, then commit with
  `paths=["src/tableau_local_mcp/tools/dashboard_layout.py"]`.
  Suggested message: `refactor(tools): type and lint clean-up of dashboard layout tools`.
