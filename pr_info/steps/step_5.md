# Step 5: Range size needs complete bounds

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md`: tests first, then the
> code. One commit: tests, code, docs and passing checks. Steps 1 to 4 are done.

## Goal

- `tableau_set_dashboard_size` with `size_type="range"` takes a minimum and a maximum each
  completely (width and height) or not at all. Half of one is refused, naming the missing input,
  before anything changes.
- The check reports a dashboard's own range `<size>` with half a bound. Phone layout sizes are
  not checked.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_set_dashboard_size`)
- `src/tableau_local_mcp/checks/structure.py`, `checks/run.py`, `checks/report.py`
- Tests and cases listed below
- Docs: `tests/LLM_TEST_PLAN.md`

## WHAT

`dashboard_layout.py`: inside the `range` branch, a check after the existing "at least one bound"
check and before "min must not exceed max". No new function. The tool and `Field` descriptions
stay unchanged; the rule is in the message.

`checks/structure.py`:

```python
def range_size_findings(root: etree._Element) -> list[Finding]:
    """A dashboard's own <size sizing-mode='range'> with a width but no height of a bound, or the reverse."""
```

## HOW

- Order in the `range` branch:
  1. the four `_check_dashboard_size` calls, first and unchanged (1 to 2147483647);
  2. "range needs at least one of …";
  3. the new completeness check;
  4. "minwidth must not exceed maxwidth" / "minheight must not exceed maxheight";
  5. then the size changes, as today.
- Update the docstring's `Raises:` line.
- `checks/run.py`: add `*range_size_findings(root)`.
- `checks/report.py`: `HINTS["dashboard-size"] = "tableau_set_dashboard_size"`.

## ALGORITHM

```
tool, range branch:
    for a, b in (("min_width", "min_height"), ("max_width", "max_height")):
        given = [n for n in (a, b) if getattr(params, n) is not None]
        if len(given) == 1:
            missing = b if given == [a] else a
            raise ToolFailure(f"range needs {a} and {b} together; {missing} is missing.")
range_size_findings(root):
    for each dashboards/dashboard with size = find("size") and size.get("sizing-mode") == "range":
        for bound in ("min", "max"):
            w, h = size.get(bound + "width"), size.get(bound + "height")
            if (w is None) != (h is None): Finding("problem", "dashboard-size",
                f"dashboard {name!r}", f"range size has {have} without {lack}")
```

## DATA

- Tool message, e.g. `range needs min_width and min_height together; min_height is missing.`
- A `Finding` with kind `"dashboard-size"` and owner `"dashboard 'Dash'"`. Message, e.g.
  `range size has minwidth without minheight`.

## TESTS

Write first:

- **New `tests/tools/test_dashboard_range_size.py`** (fixture `dashboard_workbook`).
  - Parametrized refusal. The measured broken combinations, plus a lone height:
    - `{min_width}` → `min_height` missing
    - `{max_width}` → `max_height`
    - `{min_width, max_width}` → `min_height`
    - `{min_width, max_height}` → `min_height`
    - `{min_width, min_height, max_width}` → `max_height`
    - `{min_height}` → `min_width`
    - `{max_height}` → `max_width`

    Each: the exact message, and the cached workbook XML unchanged.
  - Parametrized success: min pair only, max pair only, all four. Each: exactly the given bounds
    written, `sizing-mode='range'`.
- **`tests/checks/test_checks.py`**, with `damage_rich`, whose dashboard `Dash` has a `<size …/>`
  and a Phone layout:
  - `<size minwidth='800' sizing-mode='range' />` → `dashboard-size` finding on
    `dashboard 'Dash'`;
  - `<size minheight='600' minwidth='800' sizing-mode='range' />` → none;
  - the Phone layout's `<size sizing-mode='vscroll' />` replaced by
    `<size minwidth='800' sizing-mode='range' />` → none.
- **`tests/checks/test_check_hints.py`.** `test_dashboard_size`:
  - `_hinted("dashboard-size", tableau_set_dashboard_size)`;
  - `_repaired(...)` on `damage_rich` with the incomplete size above, running the tool with
    `dashboard_name="Dash"`, `size_type="range"`, `min_width=800`, `min_height=600`.

Change:

- `tests/tools/test_dashboard_layout.py`:
  - `test_range_size_writes_only_given_bounds`: `min_width=800, min_height=600`; expect
    `{"sizing-mode": "range", "minwidth": "800", "minheight": "600"}`.
  - `test_range_size_min_above_max_is_an_error`: give all four, e.g. min 1200×600, max 800×900;
    same message.
  - `test_range_size_without_bounds_is_an_error`: message unchanged; it must still pass.
- `tests/tools/test_dashboard_bounds.py`:
  - `test_range_size_at_the_limits_is_written`: `min_width=1, min_height=1,
    max_width=2147483647, max_height=2147483647`; assert all four.
  - `test_dashboard_size_out_of_range_is_refused` passes unchanged, since the range check comes
    first.
- `tests/schema_cases/cases_dashboards.py`, case `set_dashboard_size-range`:
  - inputs min 800×600, max 1600×1200;
  - xpath `[@minwidth='800'][@minheight='600'][@maxwidth='1600'][@maxheight='1200']`.
- `tests/schema_cases/reply_cases_dashboards.py`, case `set_dashboard_size-range_short`:
  - setup min 800×600, max 1600×1200; call `max_width=1200, max_height=1000`;
  - `expect` unchanged; `absent` keeps naming no bound.
  - Regenerate `tests/reply_snapshot.json` with `UPDATE_REPLY_SNAPSHOT=1` (see
    `tests/schema_cases/test_reply_snapshot.py`), review the diff, then rerun without it.

Docs:

- `tests/LLM_TEST_PLAN.md`, DASH-04 check: "In the end mode `range` with minimum width 800, a
  minimum height and no leftover fixed size".

Slow or integration tests: none.
