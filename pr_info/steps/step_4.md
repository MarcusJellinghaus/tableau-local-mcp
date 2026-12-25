# Step 4: Clean `xml_helpers.py`, update CLAUDE.md, final verification

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`).
> Clean `src/tableau_local_mcp/xml_helpers.py` and update the one sentence in
> `.claude/CLAUDE.md` as described below. Behaviour stays unchanged. Then run the final
> verification and delete the scratch probe files. Produce exactly one commit;
> among source files it holds only `xml_helpers.py` and `.claude/CLAUDE.md`. The
> `pr_info/TASK_TRACKER.md` checkbox update is exempt and goes into the same commit.

## Precondition

`.scratch/test_probe_30.py`, `.scratch/probe_30_tools.json`,
`.scratch/probe_30_helpers.json` and `.scratch/probe_30_test_count.txt` exist (created
in step 1). If one is missing, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`
- `.claude/CLAUDE.md`, section "Code quality checks"

## WHAT

`xml_helpers.py`:

- Delete both header lines: `# mypy: ignore-errors` and
  `# ruff: noqa: ANN001, ANN202, D205, D209, D212, DOC201, DOC501, S105, UP045`.
- UP045: `_find_datasource(tree: etree._ElementTree, datasource_name: str | None)`;
  replace `from typing import Optional` with `from typing import Any`.
- Signatures (ANN001, ANN202, mypy `no-untyped-def`); `ws` stays non-optional:
  ```python
  def _find_ws_datasource(root: etree._Element, ws: etree._Element, datasource_name: str | None = None) -> tuple[etree._Element, str]
  def _find_column_in_ds(ds: etree._Element, field_name: str) -> etree._Element | None
  def _resolve_field_full(simple_name: str, ds_elem: etree._Element, ds_name: str) -> dict[str, Any] | None
  ```
- S105: rename the loop variable `match_pass` → `match_by` in `_resolve_field_full`
  (all three uses).
- Docstrings (Google style), turning the existing "Returns …" prose into the `Returns:`
  section instead of adding a second description:
  - `_find_datasource`: summary line, body, `Returns:` (element, caption or name),
    `Raises: ValueError` (none found, ambiguous, or not found).
  - `_sanitize_field_name`, `_insert_in_ds_order`: `Returns:` section from existing text.
  - `_resolve_field_full`: `Returns:` lists the keys really returned —
    `qualified_ref`, `qualified_name`, `column_elem`, `internal_name`, `prefix`, `suffix`,
    `derivation`, `ci_type` — or `None` when no column matches. Drop the non-existent
    `column_instance_elem`.
  - `_find_ws_datasource`: keep the strategy list; `Returns:` (element, internal name);
    `Raises: ValueError`.
  - `_find_column_in_ds`: summary line; `Returns:` the column element or `None` (fixes D209).
- If mypy now reports errors inside the typed bodies, fix them with local annotations
  (e.g. `top_ds: dict[str, etree._Element] = {}`, `ws_ds_names: set[str] = set()`) or
  narrowing that keeps behaviour. No `# type: ignore`, no `noqa`.

`.claude/CLAUDE.md`, sentence becomes:

> The modules under `tools/` carry their exceptions as header lines; don't fix their findings unless asked.

The rest of the section stays.

## HOW

Callers in `tools/` stay unchanged. The two newly exposed mypy errors there
(`arg-type` in `dashboard_layout.py`, `unreachable` in `filters_worksheet.py`) stay hidden
by those modules' headers; leave them for #35 and #36.

## ALGORITHM

None: annotations, docstrings and one local rename. The control flow of every function
stays as it is.

## DATA

Unchanged; `_resolve_field_full` returns the same eight-key dict or `None`.

## TESTS

No committed test changes. Final verification:

1. Probe (`-p no:cacheprovider .scratch/test_probe_30.py`): both tests pass, so the
   `list_tools()` dump and the helper results match the step-1 baselines.
2. `tests/test_tool_snapshot.py` passes.
3. mypy (with `lxml-stubs`), ruff and pylint (run explicitly) green for the four core
   modules with no header lines left.
4. Full test suite green; passed count equals `.scratch/probe_30_test_count.txt`.
   Repeat a run that fails with "Failed to start a new Hyper instance" before treating it
   as a regression.
5. Delete `.scratch/test_probe_30.py`, `.scratch/probe_30_tools.json`,
   `.scratch/probe_30_helpers.json`, `.scratch/probe_30_test_count.txt`.

Slow / integration tests exercising this step: none beyond the full suite.

## Done when

- All checks above pass and the probe files are deleted.
- Formatter run, then one commit with `xml_helpers.py` and `.claude/CLAUDE.md` as its
  only source files (plus the `pr_info/TASK_TRACKER.md` checkbox update).
- The PR description states that no client-visible text changed (epic #9: list changed
  client-visible text old → new), and names the `list_tools()` probe, which matched its
  step-1 baseline, as the proof.
