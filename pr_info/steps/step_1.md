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
ALLOWED_DUMP_DIFF: dict[str, str]   # flattened path -> expected new text, the twelve entries below
REQUIRE_ALL_TEXTS: bool = False     # set to True in step 5
def _calls() -> list[tuple[str, Callable[..., Awaitable[str]], BaseModel]]  # label, tool, params
def _run_calls(tmp_path: Path) -> list[dict[str, str]]   # [{"label", "output", "xml"}, ...]
def _dump_tools() -> dict[str, Any]  # {tool name: Tool.model_dump(mode="json")}
def _flatten(obj: Any, prefix: str = "") -> Iterator[tuple[str, Any]]  # paths joined with "/"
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
old = dict(_flatten(base["tools"])); new = dict(_flatten(current["tools"]))
differing = {p for p in old.keys() | new.keys() if old.get(p, MISSING) != new.get(p, MISSING)}
write lines "path: old -> new" for every path in differing to issue34_dump_diff.txt (for the PR)
assert current["calls"] == base["calls"]
for p in differing: assert p in ALLOWED_DUMP_DIFF and _matches(p, old.get(p), new.get(p))
if REQUIRE_ALL_TEXTS: assert differing == ALLOWED_DUMP_DIFF.keys()
```

The comparison covers the union of baseline and current keys: a key present on only one side
counts as differing (`MISSING` is a sentinel). This is what catches the ten model `description`
keys, which don't exist in the baseline.

`_matches`:

- Model entries: the key is new (`old` is `MISSING`) and `new == ALLOWED_DUMP_DIFF[p]` exactly.
- The two tool entries: `inspect.cleandoc(new) == inspect.cleandoc(old) + "\n\nReturns:\n    " + ALLOWED_DUMP_DIFF[p]`.
  FastMCP uses the raw `__doc__`, so `cleandoc` removes the indentation on both sides.

**`ALLOWED_DUMP_DIFF`** (texts from the summary's "Client-visible text changes"):

| Path | Expected new text |
|---|---|
| `tableau_add_encoding/inputSchema/$defs/AddEncodingInput/description` | Input for placing a field on an encoding shelf of a worksheet. |
| `tableau_remove_encoding/inputSchema/$defs/RemoveEncodingInput/description` | Input for clearing an encoding shelf of a worksheet. |
| `tableau_set_color_palette/inputSchema/$defs/SetColorPaletteInput/description` | Input for setting a worksheet's mark color or color palette. |
| `tableau_set_legend/inputSchema/$defs/SetLegendInput/description` | Input for showing or hiding a worksheet legend. |
| `tableau_set_axis/inputSchema/$defs/SetAxisInput/description` | Input for changing a worksheet's axes. |
| `tableau_set_worksheet_format/inputSchema/$defs/SetWorksheetFormatInput/description` | Input for formatting a worksheet. |
| `tableau_add_reference_line/inputSchema/$defs/AddReferenceLineInput/description` | Input for adding a reference line to a worksheet. |
| `tableau_remove_reference_line/inputSchema/$defs/RemoveReferenceLineInput/description` | Input for removing reference lines from a worksheet. |
| `tableau_add_annotation/inputSchema/$defs/AddAnnotationInput/description` | Input for adding an annotation to a worksheet. |
| `tableau_remove_annotation/inputSchema/$defs/RemoveAnnotationInput/description` | Input for removing annotations from a worksheet. |
| `tableau_add_totals/description` | Markdown summary of the row and column totals, or a one-line error message. |
| `tableau_apply_theme/description` | Markdown summary of the applied theme, or a one-line error message. |

When the baseline is written, check that each model path's parent (`.../$defs/<Model>`) exists in
the flattened baseline and that each tool path exists. If pydantic puts the model schema
somewhere else, use the path found in the baseline.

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

Before keeping the baseline, assert that no call output starts with `Error` (this also covers the
`Error applying theme` and `Error setting tooltip` prefixes), and that call 11 does not return
`No reference lines found`. This makes sure calls 9, 11–14, 16 and 17 reach the success paths that
steps 3–5 rely on. If a check fails, adjust `PROBE_TWB` and record the baseline again; the code
under `src/` stays unchanged.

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
- Run the probe (Part A): it passes. The calls equal the baseline, and every dump difference is an `ALLOWED_DUMP_DIFF` entry with exactly the expected text (here the four model docstrings above).
- Run `tests/test_tool_snapshot.py` on its own.
- Slow or integration tests for this step: none.
