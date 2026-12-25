# Step 11: container direction

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_11.md`). Implement step 11 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

`tableau_add_dashboard_container` writes `layoutDirection` instead of `param="horz"` / `"vert"`. Its reply
"(use to add child zones)" is untrue.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_add_dashboard_container`)
- `tests/tools/test_dashboard_layout.py`

## WHAT / HOW

- `attrs = {"is-fixed": "false", "type-v2": "layout-flow", "param": "horz" if ct == "horizontal" else "vert"}`
  for `_add_zone`; no `layoutDirection`.
- Reply: `**Zone ID:** {id}` without "(use to add child zones)".

## ALGORITHM

None.

## DATA

`<zone … type-v2="layout-flow" param="horz"/>`.

## TESTS

`tests/tools/test_dashboard_layout.py`, parametrised `horizontal`/`vertical` → `param` is `horz`/`vert`, no
`layoutDirection` attribute, `schema_errors == []`, and the reply doesn't contain "child zones".

Slow / integration tests: none.
