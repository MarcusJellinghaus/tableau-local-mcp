# Step 1: Probe baseline + clean up `dashboards.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`), then implement
> step 1. First write the scratch probe and capture its baseline while all three modules
> are unchanged. Then clean up `src/tableau_local_mcp/tools/dashboards.py` until the
> probe passes and all checks are green. Produce exactly one commit containing only
> `dashboards.py`.

## Precondition

- `git diff HEAD -- src/tableau_local_mcp/tools/dashboards.py src/tableau_local_mcp/tools/dashboard_layout.py src/tableau_local_mcp/tools/actions.py`
  must be empty when the baseline is written.
- If `.scratch/probe_35_baseline.json` is missing and any of the three modules differs
  from HEAD: write one line to `pr_info/.blocked.txt` and stop.
- If the baseline already exists and all three modules equal HEAD: keep the baseline
  and continue.

## TESTS (first)

- **WHERE:** `.scratch/test_probe_35.py` (gitignored, not committed), as specified in
  the summary under "Probe specification". `CLEANED: set[str] = set()` for the baseline run.
  - The "No windows" variant has no nameless worksheet. On it, a create-dashboard call
    with an unknown worksheet name records the regular
    `Error: Worksheet '…' not found. Available: …` return. On the main variant, the same
    call records the caught error raised by the nameless worksheet.
- **Run:**
  `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_35.py"], env_vars={"PYTHONHASHSEED": "0"})`.
  - The first run writes `.scratch/probe_35_baseline.json`.
  - A second run, still on unchanged code, must pass: this proves the probe is
    deterministic.
- Then set `CLEANED = {"dashboards"}`. The probe now fails, because the six model
  docstrings are missing. That is the red state.
- Committed tests: none changed. Slow or integration tests: none.

## WHERE

`src/tableau_local_mcp/tools/dashboards.py`

## WHAT

1. Delete the three header lines (lines 1–3).
2. Run ruff fix with `select=["UP006", "UP035", "UP045", "F541", "F401"]`. This handles
   `List` → `list`, `Optional[X]` → `X | None`, removes the then unused `typing` import
   (`F401`), and drops
   the `f` in `f"**Important:** …"` in `tableau_modify_dashboard`. `git status` must
   show only `dashboards.py` changed.
3. Docstrings for the six models (D101), worded exactly as in the summary table:
   `DashboardZoneInput`, `CreateDashboardInput`, `ModifyDashboardInput`,
   `RenameDashboardInput`, `RemoveDashboardInput`, `ListDashboardsInput`.
4. Docstrings for the five tools (D103): one summary line plus a one-line `Returns:`.
   `description=` stays unchanged. Example:
   ```python
   async def tableau_create_dashboard(params: CreateDashboardInput) -> str:
       """Create a dashboard with worksheet zones.

       Returns:
           Markdown confirmation, or an error message.
       """
   ```
5. mypy `arg-type`, in the "not found" branch of `tableau_create_dashboard`. Append
   exactly this to the end of the `return f"…"` line:
   `# type: ignore[arg-type]  # a fallback name would change behaviour`.
   This is the only inline suppression.
6. mypy `union-attr` in `tableau_modify_dashboard`:
   ```python
   parent = zone.getparent()
   if parent is not None:
       parent.remove(zone)
   ```
   The rest of the branch (`removed = True`, `changes.append`, `break`) stays unchanged.

## HOW

- No new imports. `ToolAnnotations` is not needed here: no decorator in this module uses
  `annotations=`.
- The two local `import uuid` statements stay. The probe patches `uuid.uuid4`, which
  they look up at call time.

## ALGORITHM

None. The only control-flow change is the `parent is not None` guard. Zones found via
`db.findall(".//zone")` always have a parent, so behaviour is unchanged.

## DATA

Return values and XML are unchanged. The `list_tools()` dump differs only by the six
model `description` entries in `$defs`.

## Checks

- The project's checks must pass on this module with the headers gone. pylint is run
  explicitly. mypy runs with `lxml-stubs` installed.
- If mypy reports `unused-ignore` on the `arg-type` ignore, `lxml-stubs` is missing:
  write one line to `pr_info/.blocked.txt` and stop. Don't delete the ignore.
- The probe passes with `CLEANED = {"dashboards"}`.
- Full test suite green with an unchanged test count. This includes the tool snapshot.
- Run the formatter, then commit with `paths=["src/tableau_local_mcp/tools/dashboards.py"]`.
  Suggested message: `refactor(tools): type and lint clean-up of dashboards tools`.
