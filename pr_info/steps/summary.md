# Summary: Type and lint clean-up 6: dashboards (#35)

## Goal

Remove the legacy checker exception headers (`# mypy: ignore-errors`, `# ruff: noqa: …`,
`# pylint: disable=…`) from three tool modules and fix every finding that then fires.
Behaviour stays unchanged. Exactly twelve client-visible texts are added; nothing else
that MCP clients see changes.

Shared rules: epic #9 ("Clean-up rules"). Dependencies #29 and #30 are merged.

## Architectural / design changes

There are none. No module, tool, model or function is added, removed, renamed or moved.
The changes are local and type-level:

- Tool decorators pass `annotations=ToolAnnotations(...)` (from `mcp.types`) instead of a
  dict literal. The values stay the same.
- `typing.List` / `Optional` become built-in `list[...]` / `X | None`.
- Bare `dict` on model fields becomes `dict[Any, Any]`, not `dict[str, Any]`: both models
  set `str_strip_whitespace=True`, and `str` keys would be stripped. The keys of
  `field_mappings` are written to the workbook.
- Docstrings are added to models, tools and validators, as the lint rules require.
- Three small code changes that keep behaviour the same:
  - `tableau_add_dashboard_filter`: the two identical worksheet loops are merged into
    one lookup that returns the existing "Worksheet … not found" error on `ws is None`.
  - `tableau_modify_dashboard`: `zone.getparent().remove(zone)` gets an
    `if parent is not None` guard.
  - `tableau_add_action`: `db_name_actual` starts as `""` instead of `None`. It is
    never used unset.
- `_build_zone` stays nested inside `tableau_build_layout_tree` and gets type hints in place.
- Exactly one inline suppression, on the `return f"…"` line of the "not found" branch in
  `tableau_create_dashboard`:
  `# type: ignore[arg-type]  # a fallback name would change behaviour`.
- No file-level exceptions and no `pyproject.toml` entries.

## Files

Modified (one commit each):

| Step | File |
|------|------|
| 1 | `src/tableau_local_mcp/tools/dashboards.py` |
| 2 | `src/tableau_local_mcp/tools/dashboard_layout.py` |
| 3 | `src/tableau_local_mcp/tools/actions.py` |

Scratch files (gitignored, never committed). Step 1 creates them and step 3 deletes them:

- `.scratch/test_probe_35.py`: the behaviour and `list_tools()` probe
- `.scratch/probe_35_baseline.json`: the baseline the probe writes on its first run

Not touched: tests (the test count stays the same), `pyproject.toml`, `.claude/CLAUDE.md`,
other tool modules (they keep their headers), `pr_info/TASK_TRACKER.md`.

## Approach (KISS)

- **Mechanical edits by ruff.** After deleting a module's headers, run ruff fix with
  `select=["UP006", "UP035", "UP045", "F541", "F401"]`. `F401` removes the `typing`
  imports that the `UP` fixes leave unused; the other rules don't. Other modules either
  keep their headers, which suppress these codes, or are already clean, so only the
  target module changes.
  Confirm with `git status`. Everything that needs judgment is edited by hand.
- **One probe with no modes.** If the baseline file is missing, the probe writes it.
  Otherwise it compares against it:
  - Outputs and resulting XML of all 14 tools must equal the baseline exactly.
  - The full `list_tools()` dump must equal the baseline with the expected texts applied
    for the modules listed in the probe's `CLEANED` set. Each step adds its module to it.
    Any other difference fails.
- The probe is the "test first" for every step. Existing tests call only
  `tableau_create_dashboard`, and no new committed tests are added.

### Probe specification (`.scratch/test_probe_35.py`)

- Imports `tableau_local_mcp.server` (registers all 80 tools) and the three tool modules.
  It calls tools with `asyncio.run(tool(Model(filepath=..., **args)))`.
- `tests/conftest.py` does not apply under `.scratch/`. So the probe clears
  `state._workbook_cache`, `_workbook_disk_state`, `_hyper_extract_cache` and
  `_hyper_extract_mtime_cache` before every scenario.
- `uuid.uuid4` is monkeypatched to a counter (`uuid.UUID(int=n)`, reset per scenario).
  Run with `env_vars={"PYTHONHASHSEED": "0"}`.
- Each scenario writes a fresh workbook to its own `tmp_path`, so parallel runs share
  nothing. It runs a sequence of tool calls and records:
  - the outputs, with `str(tmp_path)` replaced by `<TMP>`;
  - the final XML from `state._workbook_cache` (`etree.tostring`), or `None` if the
    workbook was never cached.
- Workbook XML is inline in the probe. Two variants:
  - **Main:**
    - two datasources with equal column counts, both with a `Region` column, and a
      worksheet that depends on both (`datasource-dependencies`);
    - more worksheets, one of them nameless (`<worksheet>` without `name`);
    - a dashboard with nested zones and `<size>`, and a dashboard without `<zones>` or
      `<size>`;
    - `<windows>` with a dashboard window;
    - `<actions>` with an action that has `source`, `target`, `link`, `command` and
      `clearing`.
  - **No windows:** the main variant without `<windows>`, with no `<dashboards>` element,
    and without the nameless worksheet (every worksheet has a `name`).
- Scenarios cover every branch of all 14 tools: success paths, every listed error
  return, and the edge cases above. In particular:
  - create with an unknown worksheet while a nameless worksheet exists (this raises
    today; the recorded output is the caught error). Before recording, the probe
    replaces the index in `sequence item <N>:` with `sequence item <I>:`
    (`re.sub(r"sequence item \d+:", "sequence item <I>:", out)`): `N` follows set order,
    and on Python 3.11 `hash(None)` depends on the object's address, so it can differ
    between processes;
  - create with an unknown worksheet on the "No windows" variant (no nameless worksheet):
    records the regular `Error: Worksheet '…' not found. Available: …` return;
  - create with an unknown `layout`;
  - modify removing a nested zone id;
  - add filter on the worksheet with two equally large datasources;
  - every `object_type`, `container_type`, `size_type`, and every `_build_zone` node type;
  - all three action types, with `field_mappings` keys that have surrounding spaces;
  - list / remove actions.
- `list_tools()` dump: `{t.name: t.model_dump(mode="json") for t in asyncio.run(app.mcp.list_tools())}`.
- Expected texts:
  - Model docstrings go to `inputSchema["$defs"][<Model>]["description"]` in every tool
    whose schema contains that model. They are absent in the baseline.
  - `tableau_build_layout_tree`'s description must be the baseline description plus a
    `Returns:` section reading "Markdown confirmation, or a one-line error message."
    Compare after whitespace normalisation.
- One test function does it all: write the baseline if missing, else
  `assert current == expected` (pytest shows the diff).

## Client-visible text (for the PR: old → new)

Model docstrings (old: none):

| Model | New |
|-------|-----|
| `DashboardZoneInput` | Placement of one worksheet on the new dashboard. |
| `CreateDashboardInput` | Input for creating a dashboard. |
| `ModifyDashboardInput` | Input for changing a dashboard's size, title or zones. |
| `RemoveDashboardInput` | Input for removing a dashboard. |
| `RenameDashboardInput` | Input for renaming a dashboard. |
| `ListDashboardsInput` | Input for listing a workbook's dashboards. |
| `AddDashboardObjectInput` | Input for adding a non-worksheet object to a dashboard. |
| `SetDashboardLayoutInput` | Input for moving or resizing a dashboard zone. |
| `AddDashboardFilterInput` | Input for adding a quick filter card to a dashboard. |
| `AddDashboardContainerInput` | Input for adding a layout container to a dashboard. |
| `SetDashboardDeviceInput` | Input for setting a dashboard's size mode. |

Tool description, `Returns:` section (old: none):

- `tableau_build_layout_tree`: "Markdown confirmation, or a one-line error message."

Not client-visible: the docstrings of the ten tools with `description=` and the
validator docstrings in `actions.py`.

Not to be edited: the docstrings of the three action tools, and of `ListActionsInput`,
`AddActionInput`, `RemoveActionInput` and `BuildLayoutTreeInput`.

## Constraints that apply to every step

- Behaviour unchanged. Don't fix behaviour that looks wrong (unknown `layout`, dropped
  target fields of `field_mappings`, set-order dependence).
- Model and function names unchanged (the snapshot's `$defs` use them).
- Each module stays under 600 lines. `dashboard_layout.py` reaches about 587: keep its
  docstrings to one summary line plus `Returns:`.
- mypy runs with `lxml-stubs` installed (dev extra). pylint is run explicitly.
- Run the formatter before each commit. Commit with explicit `paths`.
