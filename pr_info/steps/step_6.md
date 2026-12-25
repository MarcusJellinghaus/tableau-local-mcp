# Step 6: range size

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_6.md`). Implement step 6 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

`tableau_set_dashboard_size`: `range` without bounds reports "?–?". The decision also covers min ≤ max
and old bounds.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_set_dashboard_size`, `range` branch)
- `tests/tools/test_dashboard_layout.py`

## WHAT / HOW

Inline in the `range` branch (no new helper; only this tool writes ranges).

## ALGORITHM

```
bounds = {"minwidth": p.min_width, "maxwidth": p.max_width, "minheight": p.min_height, "maxheight": p.max_height}
given = {k: v for k, v in bounds.items() if v is not None}
if not given: return "Error: range needs at least one of min_width, max_width, min_height, max_height."
for lo, hi in (("minwidth", "maxwidth"), ("minheight", "maxheight")):
    if lo in given and hi in given and given[lo] > given[hi]: return f"Error: {lo} must not exceed {hi}."
for k in bounds: size.attrib.pop(k, None)
for k, v in given.items(): size.set(k, str(v)); size.set("sizing-mode", "range")
desc = "Range " + ", ".join(f"{k} {v}" for k, v in given.items())
```

## DATA

Reply `✅ Set dashboard size on **D** → **Range minwidth 800, maxwidth 1200**`.

## TESTS

`tests/tools/test_dashboard_layout.py`:

- range without bounds → `Error …`, workbook unchanged;
- `min_width=1200, max_width=800` → `Error …`;
- created (fixed 1200×900) dashboard, range with only `min_width=800` → `minwidth="800"`, no `maxwidth`,
  `minheight`, `maxheight`; `sizing-mode="range"`; reply contains no `?`; `schema_errors == []`.

Slow / integration tests: none.
