# Step 1: Probe baseline, then clean up `encodings.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`). First write the
> scratch probe and record the baseline from the unchanged code. Then remove the header lines
> of `src/tableau_local_mcp/tools/encodings.py` and fix all findings as listed below, keeping
> behaviour unchanged. Rerun the probe; it must pass. Run the checks the project rules require,
> including pylint explicitly and mypy with `lxml-stubs`. Run the formatter and
> `tests/test_tool_snapshot.py`, then make exactly one commit containing only `encodings.py`.

## Precondition

All five modules (`encodings.py`, `formatting.py`, `themes.py`, `annotations.py`, `tooltips.py`)
still start with their `# mypy: ignore-errors` header and have no uncommitted changes
(`git status`, `git diff`). If not, write one line to `pr_info/.blocked.txt` and stop.

## Part A — probe and baseline (not committed)

**WHERE:** `.scratch/test_probe_issue34.py`. It writes `.scratch/issue34_baseline.json` and
`.scratch/issue34_dump_diff.txt`. Delete an existing baseline file first: it must come from
the unchanged code.

**WHAT:**

```python
PROBE_TWB: str                      # workbook XML, see DATA
def _calls() -> list[tuple[str, Callable[..., Awaitable[str]], BaseModel]]  # label, tool, params
def _run_calls(tmp_path: Path) -> list[dict[str, str]]   # [{"label", "output", "xml"}, ...]
def _dump_tools() -> dict[str, Any]  # {tool name: Tool.model_dump(mode="json")}
def _flatten(obj: Any, prefix: str = "") -> Iterator[tuple[str, Any]]
def test_probe(tmp_path: Path) -> None
```

**HOW:**

- `import tableau_local_mcp.server` registers all tools, and `asyncio.run(mcp.list_tools())`
  (with `mcp` from `tableau_local_mcp.app`) gives the dump.
- Tools are called directly, for example `asyncio.run(encodings.tableau_add_encoding(AddEncodingInput(...)))`.
- XML after each call: `etree.tostring(state._workbook_cache[os.path.expanduser(str(path))], encoding="unicode")`, or `""` if the cache has no entry.
- Replace `str(tmp_path)` with `<tmp>` in outputs.

**ALGORITHM (`test_probe`):**

```
write PROBE_TWB to tmp_path / "probe.twb"; clear state._workbook_cache
current = {"calls": _run_calls(tmp_path), "tools": _dump_tools()}
if baseline missing: write current as JSON; pytest.skip("baseline written")
base = load baseline
write lines "path: old -> new" for every differing flattened tools entry to issue34_dump_diff.txt
assert current["calls"] == base["calls"]
```

**DATA:**

- `PROBE_TWB` has one datasource `federated.sales` (caption `Sales`) with
  `[Amount]` (real, measure, quantitative) and `[Region]` (string, dimension, nominal).
- It has two worksheets, each with `<table><view/><panes><pane/></panes></table>`:
  - `Sheet 1`: an empty pane.
  - `Sheet 2`: a pane holding `<customized-tooltip><formatted-text><run>old</run></formatted-text></customized-tooltip>`.
- It has one dashboard: `<dashboards><dashboard name='Dash'/></dashboards>`.

Calls, in this order, all on `probe.twb`:

1. `tableau_add_encoding`: color, `Region`, `Sheet 1`
2. `tableau_add_encoding`: size, `Amount`, `Sheet 1`
3. `tableau_remove_encoding`: size, `Sheet 1`
4. `tableau_set_color_palette`: `Sheet 1`, `palette_name="tableau10_0"`, three `custom_colors`, `reverse=True`
5. `tableau_set_legend`: `Sheet 1`, `visible=False`
6. `tableau_format_field`: `Amount`, `"$#,##0"`
7. `tableau_set_axis`: `Sheet 1`, `field_name="Amount"`, with every option set
8. `tableau_set_worksheet_format`: `Sheet 1`, with every option set
9. `tableau_apply_theme`: `worksheet_names=["Sheet 1", "Sheet 2"]`, `dashboard_name="Dash"`, with every option set
10. `tableau_add_reference_line`: `Sheet 1`, `Amount`, with `line_color`, `fill_above`, `label_text`
11. `tableau_remove_reference_line`: `Sheet 1`, no ID
12. `tableau_add_annotation`: `Sheet 1`, with `x`, `y`, `font_size`, `font_color`
13. `tableau_remove_annotation`: `Sheet 1`, with `text_match` from call 12
14. `tableau_add_totals`: `Sheet 1`, rows and columns
15. `tableau_list_tooltips`
16. `tableau_set_tooltip`: `Sheet 2`, replacing the existing tooltip; two lines using `<Region>` and `<Amount>` with bold and fontcolor
17. `tableau_set_tooltip`: `Sheet 1`, adding a new tooltip
18. `tableau_list_tooltips`

Before keeping the baseline, check that calls 1, 2, 4, 7 and 10 do not start with `Error`. If one
does, adjust `PROBE_TWB` and record the baseline again; the code under `src/` stays unchanged.

**Run:** see "Probe run command" in the summary. The first run skips ("baseline written"),
the second passes.

## Part B — `encodings.py` clean-up (committed)

**WHERE:** `src/tableau_local_mcp/tools/encodings.py`

**WHAT / HOW:**

- Delete the three header lines.
- Remove `from typing import List, Optional`. `Optional[X]` → `X | None` (×5) and
  `Optional[List[str]]` → `list[str] | None`.
- Model docstrings, as first statement of each class:
  - `AddEncodingInput`: `"""Input for placing a field on an encoding shelf of a worksheet."""`
  - `RemoveEncodingInput`: `"""Input for clearing an encoding shelf of a worksheet."""`
  - `SetColorPaletteInput`: `"""Input for setting a worksheet's mark color or color palette."""`
  - `SetLegendInput`: `"""Input for showing or hiding a worksheet legend."""`
- Tool docstrings, using the summary's template:
  - `tableau_add_encoding`: "Place a field on an encoding shelf of a worksheet." / "Markdown confirmation, or a one-line error message."
  - `tableau_remove_encoding`: "Clear an encoding shelf of a worksheet." / "Markdown confirmation, or a one-line message when nothing was found or on error."
  - `tableau_set_color_palette`: "Set a worksheet's mark color or color palette." / "Markdown list of the changes, or a one-line message when nothing changed or on error."
  - `tableau_set_legend`: "Show or hide a worksheet legend." / "Markdown confirmation, or a one-line error message."
- `for i, color in enumerate(params.custom_colors):` → `for color in params.custom_colors:`.
- Drop the `f` prefix of the placeholder-free string in the `+ "\n\n" f"**Important:** …"`
  concatenation in `tableau_set_color_palette`. Fix the other `F541` or `W1309` findings the checkers report the same way.

## TESTS

- No test files change, and the test count stays unchanged.
- Run the probe (Part A): the calls equal the baseline, and the dump diff shows only the four model docstrings above.
- Run `tests/test_tool_snapshot.py` on its own.
- Slow or integration tests for this step: none.
