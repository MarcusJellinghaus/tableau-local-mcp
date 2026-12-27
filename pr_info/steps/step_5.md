# Step 5: CI matrix entry

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) only.
Step 4 is done: `tableau-local-mcp fingerprint check` exists. One commit.

## WHERE

- Modified: `.github/workflows/ci.yml`: the `push-checks` job, `strategy.matrix.check` list

## WHAT

One new matrix entry, no new job:

```yaml
          - {name: "fingerprint", cmd: "git ls-files -z -- ':(icase)*.twb' ':(icase)*.twbx' | xargs -0 -r tableau-local-mcp fingerprint check"}
```

## HOW

- `push-checks` already installs the package (`.[dev]`), so the entry point `tableau-local-mcp` exists.
- `:(icase)` matches `.TWB` / `.Twbx` too, which plain `git ls-files '*.twb'` on Linux does not. In a git pathspec, `*` also matches `/`, so every folder is covered.
- `-z` with `xargs -0` passes names with spaces safely.
- `xargs -r` doesn't run the command with an empty list, which would be a usage error.
- xargs exits non-zero (123) when the command exits 1 or 2, so the job fails.
- Place the entry after `vulture`, before `file-size`.

## ALGORITHM

none

## DATA

none

## TESTS

None to write: CI configuration. `tests/sample_workbooks/basic/demo.twbx`, the only tracked workbook, is clean: step 2 tests that.

Slow or integration tests: none.
