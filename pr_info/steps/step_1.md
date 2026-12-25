# Step 1 — Probe + baseline; clean up `worksheets_create.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> First write the scratch probe and record its baseline on the **unchanged** code.
> Then remove the checker header lines from
> `src/tableau_local_mcp/tools/worksheets_create.py`, fix every finding as described
> below, run the formatter and the project's checks, rerun the probe and the full test
> suite, and make exactly one commit containing only that module and `pr_info/TASK_TRACKER.md`.
> Behaviour must not change.

## Part A — scratch probe (test first, not committed)

### WHERE

- `.scratch/test_probe_issue33.py` (new, gitignored)
- `.scratch/issue33_baseline.json` (written by the first run)
- `.scratch/issue33_text_diffs.txt` (written by later runs)

### WHAT

```python
WORKBOOK: str                                   # one synthetic .twb string
def _write(tmp_path: Path, case_id: str, windows: bool) -> str   # fresh file per call
CASES: list[tuple[str, Callable[..., Awaitable[str]], dict[str, Any], bool]]
    # (case_id, tool function, kwargs without filepath, with_windows)
def _run_cases(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, dict[str, str | None]]
def _tools_dump() -> dict[str, Any]             # {tool name: tool.model_dump(mode="json")}
def _diff(old: Any, new: Any, path: str) -> list[tuple[str, Any, Any]]   # recursive
def test_probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None
```

### HOW

- Import `tableau_local_mcp.server` (registers all tools), `app.mcp`, `state`, and the
  12 tool functions from the four `tools.worksheets_*` modules. `@mcp.tool` returns the
  original async function, so call it directly.
- Model class per tool: `inspect.signature(tool).parameters["params"].annotation`.
- Patch `uuid.uuid4` with `monkeypatch.setattr(uuid, "uuid4", ...)` returning
  `uuid.UUID(int=n)` from a counter that restarts at 0 for every case (the function-level
  `import uuid` in `tableau_duplicate_worksheet` gets the same module object).
- Run with `env_vars={"PYTHONHASHSEED": "0"}` and
  `extra_args=["-p", "no:cacheprovider", "-o", "addopts=", ".scratch/test_probe_issue33.py"]`.

### ALGORITHM

```
for case_id, tool, kwargs, windows in CASES:
    reset uuid counter; path = _write(tmp_path, case_id, windows)
    out = asyncio.run(tool(Model(filepath=path, **kwargs)))
    tree = state._workbook_cache.get(path); xml = etree.tostring(tree).decode() if tree else None
    results[case_id] = {"output": out.replace(path, "<path>"), "xml": xml}
data = {"cases": results, "tools": _tools_dump()}
if baseline missing: write it (json, sort_keys) and return
assert data["cases"] == baseline["cases"]
diffs = _diff(baseline["tools"], data["tools"], ""); write diffs to issue33_text_diffs.txt
assert every diff path ends with "description"
```

### DATA

`WORKBOOK` must contain:

- datasources: `Parameters`; `federated.a` (caption `Sales`) with `Amount` (real
  measure), `Region` and `Category` (string dimensions), `Profit Ratio` (real measure
  with a `<calculation>` child); `federated.b` (caption `Returns`) with one measure and
  one dimension.
- worksheets: `Sheet 1` (table/view with `<datasources>`, `<datasource-dependencies
  datasource='federated.a'>`, panes/pane/mark, rows, cols); `Sheet 2` with dependencies
  on both datasources; one `<worksheet>` without a `name` attribute.
- a dashboard with nested zones (`zone` > `zone name='Sheet 1'`).
- `<actions>` with an action whose `source` and one whose `target` has
  `worksheet='Sheet 1'`.
- `<windows>`: worksheet windows for `Sheet 1`/`Sheet 2` with `simple-id`, and a
  dashboard window with `<viewpoints><viewpoint name='Sheet 1'/>`.

`with_windows=False` uses the same string with the `<windows>…</windows>` block removed.

`CASES` (one or more per tool, success and error paths):

- create: full encodings + title on `Sales`; `measure_filter`; no `datasource_name`
  (multiple-datasources error); unknown field; existing name; no `<windows>`.
- duplicate: success; source not found (nameless worksheet → `TypeError` output);
  existing new name; no `<windows>`.
- modify: mark type + title + `add_rows` with `Profit Ratio` + `clear_cols`; title `""`;
  invalid mark; unknown field; no changes; not found (nameless worksheet).
- reorder: `Sheet 2` with `Profit Ratio` and a qualified `[...]` ref; not found; no changes.
- swap, set mark type (valid, invalid), list, rename (exact and case-insensitive),
  remove (`Sheet 1`: zones, viewpoints, actions; not found; no `<windows>`),
  set title (fonts; `hide_title=True`), set size (`fixed` with width/height; invalid).
- combo: success with colors on `Sales`; unknown measure; no `<windows>`.

### Precondition checks

- Run the probe twice on the unchanged code: the first run writes the baseline; the
  second run compares against that baseline (don't delete it) and must pass, which
  confirms the `uuid.uuid4` and `PYTHONHASHSEED` fixing. If the second run fails, write
  one line to `pr_info/.blocked.txt` and stop.

## Part B — clean up `worksheets_create.py`

### WHERE

`src/tableau_local_mcp/tools/worksheets_create.py`

### WHAT / HOW

- Delete the three header lines.
- `from typing import List` → removed; `List[str]` → `list[str]` (4 fields).
- `from mcp.types import ToolAnnotations`;
  `annotations=ToolAnnotations(title="Create a New Worksheet", readOnlyHint=False)`.
- `CreateWorksheetInput` fields `datasource_name`, `color`, `size`, `label`, `title`:
  keep `str` with default `None`; add
  `# type: ignore[assignment]  # str | None would change the input schema` on the first
  line of each field.
- `validate_filepath` docstring (same as `tools/sets.py`):
  ```
  """Check that the path names a .twb or .twbx file.

  Returns:
      The unchanged path.

  Raises:
      ValueError: If the path has another extension.
  """
  ```
- `tableau_create_worksheet` docstring: append
  ```

      Returns:
          Markdown summary of the new worksheet, or a one-line error message.
  ```
- `for fname, info in resolved.items():` → `for info in resolved.values():`.
- Final return: `"\n" f"**Important:** …"` → drop the `f` of the placeholder-free part.
- `def _build_shelf(field_names: list[str]) -> str:` with
  `refs: list[str] = [...]` inside.
- `DuplicateWorksheetInput` docstring: `"""Input for duplicating a worksheet."""`.
- `tableau_duplicate_worksheet` docstring:
  ```
  """Clone a worksheet and its window under a new name.

  Returns:
      Markdown result, or an error message.
  """
  ```
- `tableau_duplicate_worksheet`, insert after source:
  ```
  parent = source_ws.getparent()
  if parent is not None:
      idx = list(parent).index(source_ws)
      parent.insert(idx + 1, new_ws)
  ```
- Not-found return in `tableau_duplicate_worksheet`: append
  `  # type: ignore[arg-type]  # a fallback name would change behaviour`.
- `nsmap` in `tableau_create_worksheet` is used and stays. Leave the function-level
  `import copy` / `import uuid` as they are.

### Precondition checks

- If mypy reports `unused-ignore` on the `arg-type` ignore, `lxml-stubs` is missing:
  write one line to `pr_info/.blocked.txt` and stop (don't delete the ignore).
- If any other finding can only be silenced by a suppression, or its fix would change
  behaviour, write one line to `pr_info/.blocked.txt` and stop.

### DATA

No return value or data structure changes.

## TESTS

- Test files written or changed: none in `tests/`; the scratch probe above.
- Slow or integration tests exercising this step: none (existing
  `tableau_create_worksheet` tests run in the normal suite).
- Probe result: cases identical to the baseline; `issue33_text_diffs.txt` lists only
  the `DuplicateWorksheetInput` description and the `tableau_create_worksheet`
  description. Test count unchanged.

## Commit

Only `src/tableau_local_mcp/tools/worksheets_create.py` and `pr_info/TASK_TRACKER.md`
(this step's ticked checkbox), e.g.
`refactor(tools): type and lint clean-up of worksheets_create`.
