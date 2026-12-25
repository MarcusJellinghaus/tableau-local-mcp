# Summary: Architecture checks and CI pipeline (#10)

## Goal

Enforce the import rules in `docs/architecture/architecture.md` with import-linter, find dead code
with vulture, check dependency declarations with deptry, and extend `.github/workflows/ci.yml` to
the structure of mcp-coder's `ci.yml`, adjusted to this project.

No change to `src/` or to tool behaviour: the existing tests pass and `tests/tool_snapshot.json`
stays unchanged.

## Architectural / design changes

- **Import rules become enforced, not just documented.** `.importlinter` holds two contracts:
  - *Layers* (`exhaustive = True`, container `tableau_local_mcp`):
    `__main__` → `server` → `tools` → `hyper_engine` → `workbook_io` →
    `app | state | xml_helpers | models_common`. The bottom four are independent of each other.
    `exhaustive` makes the check fail for a new top-level module until it is assigned a layer.
  - *Independence* of `tableau_local_mcp.tools.*`: tool modules don't import each other.
- **Dead-code check by rule, not by list.** vulture ignores the decorators `@mcp.tool`,
  `@field_validator`, `@pytest.fixture` and the names `model_config`, `cls`, so new tools and
  validators need no whitelist entry. `vulture_whitelist.py` exists because the CI command names
  it; it holds at most `custom_value` until #45 is merged.
- **Dependency hygiene.** deptry runs on `src` only, with `dev` as dev group.
- **CI follows mcp-coder's model:**
  - push → first-line checks (`push-checks`)
  - PR → backup checks (`pr-checks`) and advisory checks (`check-sensitive-files`)
  - main push and dispatch → both sets
  - `unit-tests` on every event, now with coverage (information only) and a JUnit artifact.
  - Install through `astral-sh/setup-uv` with `uv pip install --system`; every action pinned to a
    commit SHA with a version comment.

## Done during planning

`pyproject.toml`, `dev` extra: added `pytest-cov`, `diff-cover`, `import-linter`, `vulture`,
`deptry`. Unpinned, like the rest of the `dev` list.

## Files

| File | Change | Step |
|---|---|---|
| `.importlinter` | new: the two contracts | 1 |
| `docs/architecture/architecture.md` | one sentence: import-linter enforces the import rules | 1 |
| `pyproject.toml` | `[tool.vulture]` | 2 |
| `vulture_whitelist.py` | new: header docstring, `custom_value` only if still reported | 2 |
| `pyproject.toml` | `[tool.deptry]` | 3 |
| `.claude/CLAUDE.md` | one sentence in "Code quality checks" | 3 |
| `.github/workflows/ci.yml` | new job `check-sensitive-files` | 4 |
| `.github/workflows/ci.yml` | header comment, uv install, `import-linter` + `vulture` entries, new job `pr-checks` (`deptry`) | 5 |
| `.github/workflows/ci.yml` | `unit-tests`: uv install, coverage, diff-cover, test-results artifact | 6 |

No folders or Python modules are created; `src/` and `tests/` are not touched.

## Steps

1. import-linter contracts and the architecture doc sentence
2. vulture configuration and whitelist
3. deptry configuration and the CLAUDE.md sentence
4. CI: `check-sensitive-files`
5. CI: uv install, new check entries, `pr-checks`, header comment
6. CI: coverage and test results in `unit-tests`

## Not in scope

tach, no-url-deps, forbidden-calls, integration tests, Qt libraries, vscodeclaude install test,
lowest-deps run, coverage badge, `tools/ci_coverage_summary.py`, `tools/read_github_deps.py`,
"Environment info" step, bandit, ruff `C901` / `PLC0415` (#66), a permanent test for the contracts.

## Reference

mcp-coder's `ci.yml` (reference project `mcp_coder`, `.github/workflows/ci.yml`) is the model for
steps 4–6. SHA pins taken from it:

- `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`
- `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`

`actions/checkout` and `actions/setup-python` keep the pins already in this repo's `ci.yml`.
