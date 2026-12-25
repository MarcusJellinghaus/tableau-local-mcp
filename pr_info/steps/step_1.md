# Step 1: import-linter contracts

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`: add `.importlinter`
> with the two contracts and one sentence in `docs/architecture/architecture.md`. Do not change
> `src/` permanently. Run the project's checks and tests, then commit (one commit).

## WHERE

- `.importlinter` (new, project root, INI format)
- `docs/architecture/architecture.md`

## WHAT

`.importlinter`:

```ini
# Enforces the import rules in docs/architecture/architecture.md. Run with: lint-imports

[importlinter]
root_package = tableau_local_mcp

# exhaustive: a new top-level module fails the check until it is assigned a layer.
[importlinter:contract:layers]
name = Layers
type = layers
containers =
    tableau_local_mcp
layers =
    __main__
    server
    tools
    hyper_engine
    workbook_io
    app | state | xml_helpers | models_common
exhaustive = True

[importlinter:contract:tools-independent]
name = Tool modules don't import each other
type = independence
modules =
    tableau_local_mcp.tools.*
```

`docs/architecture/architecture.md`, after the paragraph "Imports run one way: …", one sentence:
"import-linter enforces these rules (`.importlinter`)."

## HOW

- Plain `lint-imports` picks up `.importlinter` from the project root; don't use `--config`.
- `hyper_engine` imports `workbook_io`, so the two are separate layers.

## ALGORITHM

```
write .importlinter
run lint-imports                     -> both contracts kept
temporarily add `import tableau_local_mcp.server` to one tool module
run lint-imports                     -> Layers contract broken
revert that line; git diff on src/ must be empty
add the doc sentence
```

## DATA

None (configuration only).

## Precondition

If either contract is broken on the unchanged code, write one line to `pr_info/.blocked.txt`
naming the broken contract and stop.

## TESTS

- No new test files: a permanent test would only test import-linter itself.
- Required by the issue: `run_lint_imports_check` passes; the temporary-import check above fails
  as expected and is reverted.
- Existing tests pass; slow or integration tests: none.
