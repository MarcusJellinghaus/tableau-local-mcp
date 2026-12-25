# Step 1: Baseline probe, then clean up `calc_fields.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> First create the scratch probe and record the baseline, **before editing any source**.
> Then remove the exception header from `src/tableau_local_mcp/tools/calc_fields.py`
> and fix its findings as described below, without changing behaviour or client-visible
> text. Verify with the probe, run the formatter, and make exactly one commit containing
> only `calc_fields.py`.

## Part A: Probe and baseline (not committed)

### WHERE

- `.scratch/test_probe_31.py` (new, gitignored)
- `.scratch/probe_31/` (work folder and output files)

### Precondition

- The working tree has no changes under `src/`. If it does, write one line to
  `pr_info/.blocked.txt` and stop.

### WHAT

```python
def test_probe_31() -> None: ...
def _normalise(text: str) -> str: ...      # Context: 0x… and tmp… placeholders
def _dump_tools() -> str: ...              # full list_tools() dump as JSON
def _run(tool, model, **kwargs) -> str: ...  # asyncio.run(tool(model(**kwargs)))
```

### HOW

- `import tableau_local_mcp.server` (registers all 80 tools); `from tableau_local_mcp.app import mcp`.
- Tool modules: `calc_fields`, `sets`, `parameters`, `analysis_visuals`, `hyper`,
  plus `worksheets_create`, `sorts` and `dashboards` (setup only) from `tableau_local_mcp.tools`.
- Fixtures: `sys.path.insert(0, <repo>/tests)`, then
  `from conftest import RICH_TWB, _write_credit_hyper`.
- Work folder `Path(__file__).parent / "probe_31" / "work"`: `shutil.rmtree` and
  recreate on every run, so paths in the output are identical between runs.

### ALGORITHM

```
work = fresh .scratch/probe_31/work; write work/rich.twb = RICH_TWB; _write_credit_hyper(work/credit.hyper)
out = [_dump_tools()]
for label, tool, model, kwargs in CALLS: out.append(f"## {label}\n{_normalise(_run(...))}")
text = "\n".join(out)
if env PROBE_31_BASELINE == "1": write baseline.txt; return
assert baseline.txt exists (fail otherwise); write current.txt; assert text == baseline
```

### DATA

- `_dump_tools()`: `json.dumps([t.model_dump(mode="json") for t in sorted(tools, key=name)], indent=2, sort_keys=True)`
  with `tools = asyncio.run(mcp.list_tools())`.
- `CALLS`, in order, on `work/rich.twb` unless noted:
  1. `tableau_list_parameters` (none yet)
  2. `tableau_add_parameter`: "Threshold", `real`, "0.2", range 0–1, step "0.05"
  3. `tableau_add_parameter`: "Region Pick", `string`, "West", `list`, allowed ["East", "West"]
  4. `tableau_modify_parameter`: "Threshold", new value/min/max/step
  5. `tableau_list_parameters`
  6. `tableau_remove_parameter`: "Region Pick"
  7. `tableau_add_set`: manual "West Only" on "Region", members ["West", "East"]
  8. `tableau_add_set`: Top N "Top Regions" on "Region", `top_n=3`, `top_by_field="Amount"`
  9. `tableau_list_sets`
  10. `tableau_remove_set`: "West Only"
  11. `tableau_add_calculated_field`: "Double", `[Amount] * 2`
  12. `tableau_list_calculated_fields`
  13. `tableau_remove_calculated_field`: "Double"
  14. `tableau_create_worksheet` (setup): "By Region", rows ["Region"], cols ["Amount"],
      `mark_type="Bar"`, `color="Region"`
  15. `tableau_add_sort` (setup): worksheet "By Region", field "Region", direction "DESC"
  16. `tableau_create_dashboard` (setup): "Overview", worksheets [{"worksheet_name": "By Region"}],
      `title="Overview"`
  17. `tableau_analyze_visuals` (all sheets and dashboards). Runs the encodings, filters
      and `**Sorts:**` branches, `_analyze_dashboard` and `_analyze_actions`; "Sheet 1"
      (automatic) plus "By Region" (Bar) give the `PYTHONHASHSEED` check more than one mark type.
  18. `tableau_list_hyper_tables` on `work/credit.hyper`
  19. `tableau_describe_hyper_table`: schema "public", table "t"
  20. `tableau_query_hyper`: `SELECT "Credit Limit" FROM "public"."t" ORDER BY 1 LIMIT 5`
  21. `tableau_query_hyper`: invalid SQL hitting the "SQL Syntax Error" hint (e.g. `SELEC 1`)

### Baseline procedure

1. Run the full test suite on the unchanged code; write the passed-test count to
   `.scratch/probe_31/test_count.txt`.
2. Run the probe with `env_vars={"PYTHONHASHSEED": "0", "PROBE_31_BASELINE": "1"}`.
3. Check `baseline.txt`: all 14 tool names appear with real output (not a `model`
   validation error), call 17 shows the `**Sorts:**` and dashboard sections, and call 21
   contains `SQL Syntax Error`. If not, fix the probe
   arguments and repeat step 2.
4. Run the probe once without `PROBE_31_BASELINE`: it must pass (proves it is stable).

## Part B: `calc_fields.py`

### WHERE

`src/tableau_local_mcp/tools/calc_fields.py`

### WHAT

- Delete the two header lines (`# mypy: ignore-errors`, `# ruff: noqa: D102, UP045`).
- `from mcp.types import ToolAnnotations`; each of the 3 decorators:
  `annotations=ToolAnnotations(title=..., readOnlyHint=..., destructiveHint=..., idempotentHint=..., openWorldHint=...)`
  with the same values.
- `Optional[str]` → `str | None` (2×); drop `from typing import Optional`.
- Docstrings for the 3 validators, e.g.:

```python
def validate_filepath(cls, v: str) -> str:
    """Check that the path names a .twb or .twbx file.

    Returns:
        The unchanged path.

    Raises:
        ValueError: If the path has another extension.
    """
def validate_datatype(cls, v: str) -> str:
    """Check that the datatype is one Tableau supports for calculated fields.

    Returns:
        The unchanged datatype.

    Raises:
        ValueError: If the datatype is not allowed.
    """
```

- Fix anything else that fires once the header is gone (fix, don't suppress).

### DATA

Unchanged: tool return strings, model schemas.

### TESTS

- Test files to write or change: none (scratch probe only).
- Tests exercising this step: `tests/test_server.py` (`tableau_add_calculated_field`),
  `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`.
- Probe passes against the baseline.
