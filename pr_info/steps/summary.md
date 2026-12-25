# Summary: Type and lint clean-up 2 (#31)

Hyper, visual analysis, parameters, sets and calculated fields.

## Goal

Remove the legacy checker exceptions (`# mypy: ignore-errors`, `# ruff: noqa: …`,
`# pylint: disable=…`) from the top of five tool modules and fix every finding that
then fires. Behaviour and all client-visible text stay unchanged.

Shared rules: epic #9, section "Clean-up rules".

## Architectural / design changes

None. Module layout, tool names, models, input schemas, annotations, descriptions and
outputs stay as they are. The changes are local and mechanical:

| Change | Effect |
|---|---|
| `annotations={...}` → `ToolAnnotations(...)` from `mcp.types`, same values | typed decorator call; same annotations sent to clients |
| `Optional[X]` → `X \| None`, `List[str]` → `list[str]` | modern syntax; pydantic emits the same JSON schema |
| Bare `dict` / `list` in `analysis_visuals.py` → `dict[str, Any]` / `list[dict[str, Any]]` | mypy strict; no TypedDicts |
| Docstrings on `validate_*` methods (with `Returns:` and `Raises:`) and on private helpers (with `Returns:`) | D102 / DOC201; not sent to clients |
| f-strings without placeholders → plain strings | F541 / W1309; same text |
| Nested `with` → one parenthesised `with (a as x, b as y):` in two Hyper tools | SIM117; re-indents both bodies |
| `S608` in `hyper.py`: three real queries get an inline `# noqa: S608  # TableName escapes the name` on the f-string line; the "SQL Syntax Error" hint moves into a plain local string | no file-level suppression; same output |
| Nested `if` → one `and` condition in `_format_param_value` | SIM102 |

No file-level exceptions, no `pyproject.toml` entries. Other modules keep their headers.

## Files

Modified (one commit each, in this order):

- `src/tableau_local_mcp/tools/calc_fields.py` (step 1)
- `src/tableau_local_mcp/tools/sets.py` (step 2)
- `src/tableau_local_mcp/tools/parameters.py` (step 3)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (step 4)
- `src/tableau_local_mcp/tools/hyper.py` (step 5)

Created (plan only): `pr_info/steps/summary.md`, `pr_info/steps/step_1.md` … `step_5.md`.

Not committed, gitignored, deleted in step 5:

- `.scratch/test_probe_31.py`: the before/after probe
- `.scratch/probe_31/`: probe work folder, `baseline.txt`, `current.txt`, `test_count.txt`

No test files change; the test count stays the same.

## Verification approach (shared by all steps)

The 14 tools in these modules are mostly not called by any test, and the tool snapshot
ignores descriptions. Verification is therefore one scratch probe, created in step 1
**before any edit**, that writes one text file containing:

1. a full `list_tools()` dump of all 80 tools (name, description, input schema,
   annotations, output schema), sorted by name;
2. the outputs of all 14 tools, run in one chain on one workbook and one `.hyper` in
   a fixed folder.

The first run (env `PROBE_31_BASELINE=1`) writes `baseline.txt`. Every later run writes
`current.txt` and asserts it equals the baseline. A missing baseline fails the probe;
it never creates a new one silently.

Run it with:

```
run_pytest_check(
    extra_args=["-p", "no:cacheprovider", "-n", "0", ".scratch/test_probe_31.py"],
    env_vars={"PYTHONHASHSEED": "0"},
)
```

- `PYTHONHASHSEED=0`: `_analyze_worksheet` builds `mark_type` from a set; its order
  must be stable between runs. Don't sort it in the code.
- The probe replaces `Context: 0x…` ids and `tmp…` temp folder names in Hyper error
  texts with fixed placeholders.
- Hyper occasionally fails to start ("Failed to start a new Hyper instance"): rerun the
  probe before treating a diff as a regression.

## Per-step done criteria

- The module's header lines are gone; mypy (with `lxml-stubs` installed), ruff and pylint
  report nothing for the module. Run pylint explicitly.
- The probe passes (baseline identical).
- Full test suite green (test count unchanged) and `tests/test_tool_snapshot.py` passes
  on its own. This applies to every step, not only step 5.
- All five modules stay under 600 lines (`analysis_visuals.py` ends at about 560:
  keep its docstrings short).
- Formatter run, then one commit containing only that module.
